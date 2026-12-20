from datetime import date
import hashlib

from custom_components.jmg_traiteur.parse import (
    Semaine, hash_mot_de_passe, lundi_de_la_semaine, parse_accueil, parse_menu,
)
from samples import ACCUEIL, LOGIN_REFUSE, MENU_52, MENU_53


def test_hash_comme_le_site():
    # Le site calcule calcMD5(mdp.toUpperCase()) en JavaScript.
    assert hash_mot_de_passe("abc") == "902fbdd2b1df0c4f70b4a5d23525e932"
    assert hash_mot_de_passe("Abc") == hashlib.md5(b"ABC").hexdigest()


def test_accueil():
    a = parse_accueil(ACCUEIL)
    assert a.id_cli == "ABCDEF0123456789ABCDEF"
    assert (a.repas_a_payer, a.montant_a_payer) == (7, 56.14)
    assert [(s.numero, s.menu_id) for s in a.semaines] == [(52, "M52"), (53, "M53")]


def test_connexion_refusee():
    assert parse_accueil(LOGIN_REFUSE).id_cli is None


def test_lundi_passage_d_annee():
    today = date(2026, 12, 20)
    assert lundi_de_la_semaine(Semaine(53, "du 28/12 au 01/01", "x"), today) == date(2026, 12, 28)
    assert lundi_de_la_semaine(Semaine(1, "du 04/01 au 08/01", "x"), today) == date(2027, 1, 4)
    # Sans dates lisibles : semaine ISO la plus proche.
    assert lundi_de_la_semaine(Semaine(1, "", "x"), today) == date(2027, 1, 4)
    assert lundi_de_la_semaine(Semaine(53, "", "x"), today) == date(2026, 12, 28)
    assert lundi_de_la_semaine(Semaine(2, "", "x"), date(2027, 1, 3)) == date(2027, 1, 11)


def test_menu():
    m = parse_menu(MENU_52, date(2026, 12, 21))
    assert list(m) == [date(2026, 12, d) for d in (21, 22, 23, 24)]
    assert m[date(2026, 12, 21)].plats == [
        "Carottes râpées", "Poulet rôti et frites", "Yaourt nature 'campagne de france'"]
    assert m[date(2026, 12, 21)].calories == 820
    assert m[date(2026, 12, 22)].plats == ["Velouté de potiron", "Lasagnes"]
    assert m[date(2026, 12, 22)].calories == 820
    assert not m[date(2026, 12, 23)].commande and m[date(2026, 12, 23)].calories == 0

    m = parse_menu(MENU_53, date(2026, 12, 28))
    assert m[date(2026, 12, 30)].plats == ["Pate breton", "Pommes boulangeres", 'Patisserie "surprise"']
    assert m[date(2026, 12, 31)].plats == []
