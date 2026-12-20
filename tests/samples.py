"""Pages HTML simplifiées, reprenant la structure lue par l'ancienne app AppDaemon."""

ACCUEIL = """<html><body>
<div>logo</div><div>menu</div><div>x</div><div>y</div>
<div><p>Vous avez 7 livraisons dues pour un total de 56,14€</p></div>
<form><input type="hidden" name="id-cli" id="id-cli" value="ABCDEF0123456789ABCDEF"></form>
<table class="choix-menu">
  <tr><th>Semaine</th><th>Dates</th><th></th></tr>
  <tr><td>52</td><td>du 21/12 au 25/12</td><td><button class="menu M" name="M52">Voir</button></td></tr>
  <tr><td>53</td><td>du 28/12 au 01/01</td><td><button class="menu M" name="M53">Voir</button></td></tr>
  <tr><td>1</td><td>du 04/01 au 08/01</td><td><button class="menu X" name="M01">Fermé</button></td></tr>
</table>
</body></html>"""

LOGIN_REFUSE = """<html><body><p>Utilisateur ou mot de passe incorrect</p>
<form name="connexion" action="connexion.rhtml"><input name="utilisateur"></form></body></html>"""


def _menu(jours: list[str], lignes: list[list[tuple[bool, str]]]) -> str:
    entete = "".join(f'<th class="menu-titre" colspan="2">{j}</th>' for j in jours)
    corps = ""
    for ligne in lignes:
        cells = ""
        for coche, plat in ligne:
            attr = " checked" if coche else ""
            cells += f'<td><input type="checkbox"{attr}></td><td>{plat}</td>'
        corps += f"<tr>{cells}</tr>"
    return f'<html><body><div id="SaisieMenu"><table><tr>{entete}</tr>{corps}' \
           '<tr><td colspan="4">Total</td></tr></table></div></body></html>'


# Semaine 52 : 21 au 24 décembre (4 jours affichés, vacances de Noël).
MENU_52 = _menu(
    ["Lundi", "Mardi", "Mercredi", "Jeudi"],
    [
        [(True, "Carottes râpées\n 80 Kcal"), (True, "Velouté de potiron 120"),
         (False, "Salade verte 30 Kcal"), (False, "Melon 50 Kcal")],
        [(True, "Poulet rôti   et frites 650 Kcal"), (True, "Lasagnes Calories : 700 Kcal"),
         (False, "Poisson pané 400 Kcal"), (False, "Omelette 300 Kcal")],
        [(True, "Yaourt nature 'campagne de france' 90 Kcal"), (False, "Compote 80 Kcal"),
         (False, "Fromage 110 Kcal"), (False, "Fruit 60 Kcal")],
    ],
)

# Semaine 53 : 28 au 31 décembre, le 31 sans commande.
MENU_53 = _menu(
    ["Lundi", "Mardi", "Mercredi", "Jeudi"],
    [
        [(True, "Oeuf dur fermier non ecale mayo. 210 Kcal"), (True, "Pate au poivre 250 Kcal"),
         (True, "Pate breton 200 Kcal"), (False, "Saumon fumé 150 Kcal")],
        [(True, "Cote de porc de touraine grillee 650 Kcal"), (True, "Jambon blanc froid avec beurre 180 Kcal"),
         (True, "Pommes boulangeres 400 Kcal"), (False, "Chapon 700 Kcal")],
        [(True, "Cookies 370 Kcal"), (False, "Tarte 300 Kcal"),
         (True, 'Patisserie "surprise" 330 Kcal'), (False, "Bûche 500 Kcal")],
    ],
)
