import sys
from pathlib import Path
from urllib.parse import parse_qs

sys.path.insert(0, str(Path(__file__).parent))
from samples import ACCUEIL, LOGIN_REFUSE, MENU_52, MENU_53  # noqa: E402

import aiohttp  # noqa: E402
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed  # noqa: E402
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse  # noqa: E402
from homeassistant import config_entries  # noqa: E402
from homeassistant.config_entries import ConfigEntryState  # noqa: E402
from homeassistant.core import HomeAssistant  # noqa: E402
from homeassistant.data_entry_flow import FlowResultType  # noqa: E402

BASE = "https://commande.jmg-traiteur.com"
DATA = {"username": "famille", "password": "secret"}
MENUS = {"M52": MENU_52, "M53": MENU_53}


def _form(data):
    if isinstance(data, (bytes, str)):
        return {k: v[0] for k, v in parse_qs(data if isinstance(data, str) else data.decode()).items()}
    return dict(data or {})


def register(aioclient_mock, accueil=ACCUEIL, envoyes=None):
    async def connexion(method, url, data):
        form = _form(data)
        if envoyes is not None:
            envoyes.append(form)
        ok = form.get("utilisateur") == "famille" and form.get("mdp") == "secret"
        return AiohttpClientMockResponse(method, url, text=accueil if ok else LOGIN_REFUSE)

    async def fonction(method, url, data):
        form = _form(data)
        if envoyes is not None:
            envoyes.append(form)
        if form.get("action") == "Saisir":
            return AiohttpClientMockResponse(method, url, text=MENUS[form["id-menu"]])
        return AiohttpClientMockResponse(method, url, text="ok")

    aioclient_mock.post(f"{BASE}/connexion.rhtml", side_effect=connexion)
    aioclient_mock.post(f"{BASE}/fonction.rhtml", side_effect=fonction)


async def _setup(hass, aioclient_mock, data=DATA, **kw):
    register(aioclient_mock, **kw)
    entry = MockConfigEntry(domain="jmg_traiteur", data=data, unique_id="famille", title="JMG Traiteur (famille)")
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_capteurs(hass: HomeAssistant, aioclient_mock, freezer):
    await hass.config.async_set_time_zone("Europe/Paris")
    freezer.move_to("2026-12-22T19:00:00+01:00")
    envoyes = []
    await _setup(hass, aioclient_mock, envoyes=envoyes)

    # Connexion : mot de passe en clair + son MD5 en majuscules, comme le navigateur.
    import hashlib
    assert envoyes[0] == {"utilisateur": "famille", "mdp": "secret", "mot_de_passe": hashlib.md5(b"SECRET").hexdigest()}
    saisir = [f for f in envoyes if f.get("action") == "Saisir"]
    assert [f["id-menu"] for f in saisir] == ["M52", "M53"]
    assert saisir[0]["host-time"].endswith("+1:00") and saisir[0]["id-cli"] == "ABCDEF0123456789ABCDEF"

    assert hass.states.get("sensor.jmg_traiteur_repas_a_payer").state == "7"
    assert hass.states.get("sensor.jmg_traiteur_montant_a_payer").state == "56.14"

    jour = hass.states.get("sensor.jmg_traiteur_repas_du_jour")
    assert jour.state == "Velouté de potiron, Lasagnes"
    assert jour.attributes["plats"] == ["Velouté de potiron", "Lasagnes"]
    assert jour.attributes["date"] == "mardi 22 décembre 2026"
    assert hass.states.get("sensor.jmg_traiteur_calories_du_jour").state == "820"
    demain = hass.states.get("sensor.jmg_traiteur_repas_de_demain")
    assert demain.state == "Pas de repas commandé" and demain.attributes["commande"] is False

    menus = hass.states.get("sensor.jmg_traiteur_menus")
    assert menus.attributes["2026-12-30"]["plats"][-1] == 'Patisserie "surprise"'
    assert menus.attributes["2026-12-31"]["commande"] is False
    assert menus.attributes["prochain_repas"] == "2026-12-22"
    assert menus.state.startswith("2026-12-22T18:00:00")

    # Minuit : repas du jour recalculé sans relire le site.
    appels = aioclient_mock.call_count
    freezer.move_to("2026-12-23T00:00:06+01:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert aioclient_mock.call_count == appels
    assert hass.states.get("sensor.jmg_traiteur_repas_du_jour").state == "Pas de repas commandé"
    assert hass.states.get("sensor.jmg_traiteur_calories_du_jour").state == "0"

    freezer.move_to("2026-12-28T00:00:06+01:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.jmg_traiteur_repas_du_jour").state.startswith("Oeuf dur fermier")
    assert hass.states.get("sensor.jmg_traiteur_repas_de_demain").state == "Pate au poivre, Jambon blanc froid avec beurre"


async def test_mot_de_passe_refuse_demande_reauth(hass: HomeAssistant, aioclient_mock):
    entry = await _setup(hass, aioclient_mock, data={"username": "famille", "password": "ancien"})
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert flows and flows[0]["context"]["source"] == config_entries.SOURCE_REAUTH

    r = await hass.config_entries.flow.async_configure(flows[0]["flow_id"], {"password": "faux"})
    assert r["errors"] == {"base": "invalid_auth"}
    r = await hass.config_entries.flow.async_configure(flows[0]["flow_id"], {"password": "secret"})
    assert r["type"] is FlowResultType.ABORT and r["reason"] == "reauth_successful"
    await hass.async_block_till_done()
    assert entry.data["password"] == "secret"
    assert entry.state is ConfigEntryState.LOADED


async def test_site_injoignable(hass: HomeAssistant, aioclient_mock):
    aioclient_mock.post(f"{BASE}/connexion.rhtml", exc=aiohttp.ClientError("boom"))
    entry = MockConfigEntry(domain="jmg_traiteur", data=DATA, unique_id="famille")
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_assistant(hass: HomeAssistant, aioclient_mock):
    register(aioclient_mock)
    r = await hass.config_entries.flow.async_init("jmg_traiteur", context={"source": config_entries.SOURCE_USER})
    assert r["type"] is FlowResultType.FORM
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"username": "famille", "password": "faux"})
    assert r["errors"] == {"base": "invalid_auth"}
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"username": " famille ", "password": "secret"})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    assert r["data"] == {"username": "famille", "password": "secret"}
    assert r["title"] == "JMG Traiteur (famille)"
    await hass.async_block_till_done()

    # Même compte une 2e fois : refusé.
    r = await hass.config_entries.flow.async_init("jmg_traiteur", context={"source": config_entries.SOURCE_USER})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"username": "Famille", "password": "secret"})
    assert r["type"] is FlowResultType.ABORT and r["reason"] == "already_configured"


async def test_options(hass: HomeAssistant, aioclient_mock):
    entry = await _setup(hass, aioclient_mock)
    assert entry.runtime_data.update_interval.total_seconds() == 6 * 3600
    r = await hass.config_entries.options.async_init(entry.entry_id)
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"intervalle": 3})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.runtime_data.update_interval.total_seconds() == 3 * 3600


async def test_carte_servie(hass: HomeAssistant, aioclient_mock, hass_client):
    await _setup(hass, aioclient_mock)
    client = await hass_client()
    resp = await client.get("/jmg_traiteur/jmg-traiteur-card.js")
    assert resp.status == 200
    js = await resp.text()
    assert 'customElements.define("jmg-menu-card"' in js
    assert 'await customElements.whenDefined("home-assistant")' in js
