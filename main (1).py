# main.py - Reflex Duel (duel de reflexes a deux joueurs)
# Arduino Nano ESP32 - MicroPython
#
# Les deux joueurs couvrent leur capteur de lumiere pour dire "pret".
# Feu rouge -> jaune (delai aleatoire) -> vert : le premier qui appuie sur son
# bouton gagne une colonne sur sa matrice. Premier a 8 colonnes = victoire.
# Lever la main ou appuyer avant le vert = faux depart.
# BTN_3 : appui court = changer le niveau, appui long (1 s) = nouvelle partie.

from machine import Pin, ADC, PWM, I2C
from time import ticks_ms, ticks_diff, ticks_add, sleep_ms
from random import randint
import ssd1306  # bibliotheque de l'ecran OLED (fichier ssd1306.py a copier sur la carte)

# ---------- Constantes (a ajuster pendant les tests) ----------
COLONNES_POUR_GAGNER = 8
ROUGE_MS = 1500          # duree du feu rouge
TIMEOUT_VERT_MS = 3000   # personne n'appuie apres le vert : manche annulee
RESULTAT_MS = 2500       # duree d'affichage du resultat
PRET_MS = 1000           # capteur couvert pendant 1 s = joueur pret
SEUIL_COUVERT = 0.4      # couvert si la valeur < 40 % de la lumiere ambiante
LUMIERE_MIN = 300        # sous cette valeur : piece trop sombre ou capteur debranche
# (nom, delai jaune minimum, delai jaune maximum) en ms
NIVEAUX = (("Facile", 2000, 5000), ("Normal", 1000, 6000), ("Difficile", 500, 7000))
NOTES = (440, 659)       # une note par joueur (Hz)
MAX_DUTY = 1023          # duty maximal du PWM (comme dans le cours)
ADRESSE_OLED = 0x3C
INVERSER_COLONNES = False  # True si les colonnes se remplissent de droite a gauche

# ---------- Entrees : un composant = une variable ----------
btn_j1 = Pin(Pin.board.D3, Pin.IN, Pin.PULL_UP)    # BTN_1 (joueur 1)
btn_j2 = Pin(Pin.board.D4, Pin.IN, Pin.PULL_UP)    # BTN_2 (joueur 2)
btn_menu = Pin(Pin.board.D2, Pin.IN, Pin.PULL_UP)  # BTN_3 (niveau / nouvelle partie)

adc_j1 = ADC(Pin(Pin.board.A0))  # capteur de lumiere du joueur 1
adc_j1.atten(ADC.ATTN_11DB)
adc_j2 = ADC(Pin(Pin.board.A1))  # capteur de lumiere du joueur 2
adc_j2.atten(ADC.ATTN_11DB)

# ---------- Sorties ----------
feu_rouge = Pin(Pin.board.D5, Pin.OUT)
feu_jaune = Pin(Pin.board.D6, Pin.OUT)
feu_vert = Pin(Pin.board.D7, Pin.OUT)

buzzer_j1 = PWM(Pin(Pin.board.D10, Pin.OUT))  # buzzer passif du joueur 1
buzzer_j1.freq(440)
buzzer_j1.duty(0)
buzzer_j2 = PWM(Pin(Pin.board.D11, Pin.OUT))  # buzzer passif du joueur 2
buzzer_j2.freq(440)
buzzer_j2.duty(0)

# ---------- I2C : matrices 8x8 (HT16K33) et ecran OLED ----------
i2c = I2C(0, scl=Pin(Pin.board.A5), sda=Pin(Pin.board.A4))
adresse_matrice_j1 = 0x70
adresse_matrice_j2 = 0x71  # voir i2c.scan() : la 2e matrice doit avoir une autre adresse
try:
    oled = ssd1306.SSD1306_I2C(128, 32, i2c, ADRESSE_OLED)
except OSError:
    oled = None
    print("Ecran absent : le jeu continue, les messages sont ici")

# Regroupement par joueur pour pouvoir ecrire des boucles (indice 0 = J1, 1 = J2)
btn = [btn_j1, btn_j2]
lumiere = [adc_j1, adc_j2]
feu = [feu_rouge, feu_jaune, feu_vert]
buzzer = [buzzer_j1, buzzer_j2]
ADRESSES_MATRICES = [adresse_matrice_j1, adresse_matrice_j2]

# ---------- Variables du jeu ----------
scores = [0, 0]
niveau = 1               # 0 = facile, 1 = normal, 2 = difficile
etat = "attente"         # attente, rouge, jaune, vert, resultat, victoire
t_etat = ticks_ms()      # moment du dernier changement d'etat
t_pret = None
delai_jaune = 0
t_vert = 0
message = ("", "")
meilleur = None
gagnant_final = 0
menu_avant = 1
t_menu = 0
fin_son = [0, 0]
t_clignote = 0
clignote_on = False
dernier_affichage = None
refs = [0, 0]            # lumiere ambiante de chaque capteur (calibration)


# ---------- Fonctions : sorties ----------
def afficher(l1, l2="", l3="", l4=""):
    """Ecran OLED : 4 lignes de 16 caracteres (sans accents). Redessine si ca change."""
    global dernier_affichage
    lignes = (l1, l2, l3, l4)
    if lignes == dernier_affichage:
        return
    dernier_affichage = lignes
    print(" | ".join(lignes))
    if oled is not None:
        try:
            oled.fill(0)
            for i in range(4):
                oled.text(lignes[i], 0, i * 8)
            oled.show()
        except OSError:
            pass


def allumer_feu(couleur):
    """0 = rouge, 1 = jaune, 2 = vert, None = tout eteint."""
    for i in range(3):
        feu[i].value(1 if i == couleur else 0)


def jouer(joueur, frequence, duree_ms):
    """Joue une note sans bloquer le programme (maj_sons la coupe apres duree_ms)."""
    buzzer[joueur].freq(frequence)
    buzzer[joueur].duty(MAX_DUTY // 2)  # 50 % = volume maximal
    fin_son[joueur] = ticks_add(ticks_ms(), duree_ms)


def maj_sons(maintenant):
    for i in range(2):
        if fin_son[i] != 0 and ticks_diff(maintenant, fin_son[i]) >= 0:
            buzzer[i].duty(0)
            fin_son[i] = 0


def init_matrice(adresse):
    """Matrice HT16K33 : oscillateur, affichage, luminosite."""
    try:
        i2c.writeto(adresse, bytes([0x21]))
        i2c.writeto(adresse, bytes([0x81]))
        i2c.writeto(adresse, bytes([0xE4]))  # luminosite
    except OSError:
        print("Matrice absente a l'adresse", hex(adresse))


def afficher_colonnes(joueur, nombre):
    """Allume les `nombre` premieres colonnes de la matrice du joueur (0 a 8)."""
    if INVERSER_COLONNES:
        masque = (0xFF << (8 - nombre)) & 0xFF
    else:
        masque = (1 << nombre) - 1
    donnees = bytearray(16)
    for rangee in range(8):
        donnees[rangee * 2] = masque  # les rangees sont aux adresses 0, 2, 4... 14
    try:
        i2c.writeto_mem(ADRESSES_MATRICES[joueur], 0, donnees)
    except OSError:
        print("Matrice", joueur + 1, "absente")


# ---------- Fonctions : capteurs ----------
def lire_lumiere(i):
    """Moyenne de 5 lectures (filtre le bruit). Valeur de 0 a 4095."""
    total = 0
    for _ in range(5):
        total += lumiere[i].read()
    return total // 5


def calibrer():
    """Mesure la lumiere ambiante (mains retirees) : c'est la valeur de reference."""
    for i in range(2):
        total = 0
        for _ in range(20):
            total += lumiere[i].read()
            sleep_ms(10)
        refs[i] = total // 20


def est_couvert(i):
    return lire_lumiere(i) < refs[i] * SEUIL_COUVERT


def lire_menu(maintenant):
    """BTN_3 : retourne "court", "long" ou None quand on relache le bouton."""
    global menu_avant, t_menu
    actuel = btn_menu.value()
    action = None
    if actuel == 0 and menu_avant == 1:
        t_menu = maintenant
    elif actuel == 1 and menu_avant == 0:
        duree = ticks_diff(maintenant, t_menu)
        if duree >= 1000:
            action = "long"
        elif duree >= 30:  # moins de 30 ms = rebond, on ignore
            action = "court"
    menu_avant = actuel
    return action


# ---------- Fonctions : regles du jeu ----------
def changer_etat(nouvel_etat):
    global etat, t_etat
    etat = nouvel_etat
    t_etat = ticks_ms()


def ligne_score():
    return f"J1:{scores[0]}   J2:{scores[1]}"


def fin_de_manche(gagnant, ligne2, ligne3):
    """gagnant = 0 (J1), 1 (J2) ou None (manche sans point)."""
    global message
    allumer_feu(None)
    if gagnant is not None:
        scores[gagnant] += 1
        afficher_colonnes(gagnant, scores[gagnant])
        jouer(gagnant, NOTES[gagnant], 300)
    message = (ligne2, ligne3)
    changer_etat("resultat")


def faux_depart(fautifs):
    for i in fautifs:
        jouer(i, 180, 500)
    if len(fautifs) == 2:
        fin_de_manche(None, "Faux depart x2", "Manche rejouee")
    else:
        f = fautifs[0]
        fin_de_manche(1 - f, f"Faux depart J{f + 1}", f"J{2 - f} gagne")


def nouvelle_partie():
    scores[0] = 0
    scores[1] = 0
    afficher_colonnes(0, 0)
    afficher_colonnes(1, 0)
    allumer_feu(None)
    changer_etat("attente")


# ---------- Boucle principale : une etape a chaque appel, sans attente bloquante ----------
def boucle():
    global t_pret, niveau, delai_jaune, t_vert, meilleur, gagnant_final
    global t_clignote, clignote_on
    maintenant = ticks_ms()
    maj_sons(maintenant)
    action = lire_menu(maintenant)
    couvert = [est_couvert(0), est_couvert(1)]
    appui = [btn[0].value() == 0, btn[1].value() == 0]  # 0 = appuye (bouton vers GND)
    ecoule = ticks_diff(maintenant, t_etat)  # temps passe dans l'etat actuel

    if etat == "attente":
        if action == "court":
            niveau = (niveau + 1) % len(NIVEAUX)
        elif action == "long":
            nouvelle_partie()
        if couvert[0] and couvert[1] and not appui[0] and not appui[1]:
            if t_pret is None:
                t_pret = maintenant
        else:
            t_pret = None
        j1 = "OK" if couvert[0] else ".."
        j2 = "OK" if couvert[1] else ".."
        afficher(ligne_score(), "Niv: " + NIVEAUX[niveau][0], f"J1:{j1} J2:{j2}",
                 "Couvrez capteurs")
        if t_pret is not None and ticks_diff(maintenant, t_pret) >= PRET_MS:
            t_pret = None
            allumer_feu(0)
            changer_etat("rouge")

    elif etat == "rouge" or etat == "jaune":
        afficher(ligne_score(), etat.upper(), "Main sur capteur", "Ne touchez pas")
        fautifs = [i for i in range(2) if appui[i] or not couvert[i]]
        if fautifs:
            faux_depart(fautifs)
        elif etat == "rouge" and ecoule >= ROUGE_MS:
            delai_jaune = randint(NIVEAUX[niveau][1], NIVEAUX[niveau][2])
            allumer_feu(1)
            changer_etat("jaune")
        elif etat == "jaune" and ecoule >= delai_jaune:
            allumer_feu(2)
            t_vert = ticks_ms()
            changer_etat("vert")

    elif etat == "vert":
        afficher(ligne_score(), "GO !!!", "Appuyez vite !")
        if appui[0] and appui[1]:
            fin_de_manche(None, "Egalite !", "Manche rejouee")
        elif appui[0] or appui[1]:
            gagnant = 0 if appui[0] else 1
            temps = ticks_diff(maintenant, t_vert)
            if meilleur is None or temps < meilleur:
                meilleur = temps
            fin_de_manche(gagnant, f"J{gagnant + 1} gagne", f"{temps} ms")
        elif ecoule >= TIMEOUT_VERT_MS:
            fin_de_manche(None, "Aucun appui", "Manche annulee")

    elif etat == "resultat":
        record = "" if meilleur is None else f"Record: {meilleur} ms"
        afficher(ligne_score(), message[0], message[1], record)
        if ecoule >= RESULTAT_MS:
            if max(scores) >= COLONNES_POUR_GAGNER:
                gagnant_final = 0 if scores[0] > scores[1] else 1
                jouer(gagnant_final, 1047, 800)
                changer_etat("victoire")
            else:
                changer_etat("attente")

    elif etat == "victoire":
        afficher(f"J{gagnant_final + 1} GAGNE !", ligne_score(), "Tenir BTN3 1 s", "pour rejouer")
        if ticks_diff(maintenant, t_clignote) >= 250:  # la matrice du gagnant clignote
            t_clignote = maintenant
            clignote_on = not clignote_on
            afficher_colonnes(gagnant_final, 8 if clignote_on else 0)
        if action == "long":
            nouvelle_partie()


def tout_eteindre():
    allumer_feu(None)
    buzzer[0].duty(0)
    buzzer[1].duty(0)
    afficher_colonnes(0, 0)
    afficher_colonnes(1, 0)


# ---------- Demarrage : matrices, calibration, verification des capteurs ----------
init_matrice(ADRESSES_MATRICES[0])
init_matrice(ADRESSES_MATRICES[1])
afficher_colonnes(0, 0)
afficher_colonnes(1, 0)
afficher("CALIBRATION", "Ne couvrez pas", "les capteurs")
calibrer()
while min(refs) < LUMIERE_MIN:  # erreur : on reessaie toutes les 2 secondes
    afficher("ERREUR", "Trop sombre ou", "capteur absent", "Nouvel essai...")
    sleep_ms(2000)
    calibrer()
changer_etat("attente")


def main():
    try:
        while True:
            boucle()
            sleep_ms(1)
    except KeyboardInterrupt:
        pass
    finally:
        tout_eteindre()


if __name__ == "__main__":
    main()
