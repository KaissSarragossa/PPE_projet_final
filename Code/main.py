from machine import Pin, PWM, SoftI2C, ADC, I2C
import time
import ssd1306
import random
from pins import Pins

# ==========================================
# CONFIGURATION DE L'ECRAN OLED
# ==========================================
 
i2c_matrice = I2C(
    0,
    scl=Pin(Pin.board.A5),
    sda=Pin(Pin.board.A4)
)

i2c_oled = SoftI2C(
    scl=Pin.board.A5,
    sda=Pin.board.A4
)
 
oled = ssd1306.SSD1306_I2C(128, 32, i2c_oled)
 
 
def afficher_oled(ligne1, ligne2="", ligne3=""):
    oled.fill(0)
    oled.text(ligne1, 0, 0)
    oled.text(ligne2, 0, 12)
    oled.text(ligne3, 0, 24)
    oled.show()

# ==========================================
# CONFIGURATION DES BOUTONS
# ==========================================

btn_1 = Pin(Pins.D3, Pin.IN)
btn_2 = Pin(Pins.D4, Pin.IN)
btn_3 = Pin(Pins.D2, Pin.IN)
 
# ==========================================
# CONFIGURATION DES DEL
# ==========================================
 
led_rouge = Pin(Pins.D5, Pin.OUT)
led_jaune = Pin(Pins.D6, Pin.OUT)
led_verte = Pin(Pins.D7, Pin.OUT)
 
 
# ==========================================
# CONFIGURATION DES BUZZERS
# ==========================================
 
buzzer_1 = PWM(Pin(Pins.D10))
buzzer_2 = PWM(Pin(Pins.D11))
 
INTENSITE = 655
 
 
# ==========================================
# CONFIGURATION DES CAPTEURS DE LUMIERE
# ==========================================
 
capteur_1 = ADC(Pin(Pins.A0))
capteur_2 = ADC(Pin(Pins.A1))
 
capteur_1.atten(ADC.ATTN_11DB)
capteur_2.atten(ADC.ATTN_11DB)
 
 
# ==========================================
# GESTION DU FEU TRICOLORE
# ==========================================
 
def eteindre_feu():
    led_rouge.value(0)
    led_jaune.value(0)
    led_verte.value(0)

def depart_feu():
    isGreen = False

    led_rouge.value(1)
    time.sleep(1)

    led_jaune.value(1)
    time.sleep(random.uniform(0.5, 2.5))

    led_vert.value(1)
    if led_vert.value(1):
        isGreen = True
    return isGreen
 
# ==========================================
# GESTION DES BUZZERS
# ==========================================
 
def jouer_note(buzzer, frequence, duree):
    buzzer.freq(frequence)
    buzzer.duty_u16(INTENSITE)
 
    time.sleep(duree)
 
    buzzer.duty_u16(0)
    time.sleep(0.08)
 
 
def melodie_victoire(buzzer, nom):
    print("Melodie de victoire :", nom)
 
    afficher_oled("Victoire !", nom)
 
    # DO - MI - SOL
    jouer_note(buzzer, 262, 0.20)
    jouer_note(buzzer, 330, 0.20)
    jouer_note(buzzer, 392, 0.40)
 
 
# ==========================================
# DETECTION DES CAPTEURS
# ==========================================
 
def capteurs_couverts():
    valeur_1 = capteur_1.read()
    valeur_2 = capteur_2.read()
  
    # Les valeurs doivent etre ajustees selon
    # le comportement de tes capteurs.
    return valeur_1 < 1000 and valeur_2 < 1000
 
 
def attendre_capteurs_couverts():
    afficher_oled("En attente...", "Couvrir les")
    oled.text("2 capteurs", 0, 24)
    oled.show()
 
    print("En attente des capteurs...")
 
    while not capteurs_couverts():
        time.sleep(0.1)
 
    # Petite verification pour eviter un declenchement accidentel
    time.sleep(0.3)
 
 
def attendre_capteurs_decouverts():
    while capteurs_couverts():
        time.sleep(0.1)
 
# ==========================================
# MATRICE 8x8 
# ==========================================

matrice_1 = 0x70
matrice_2 = 0x71

def afficher_colonnes(adresse, nombre):
    masque = (1 << nombre) - 1
 
    for ligne in range(0, 16, 2):
        i2c_matrice.writeto(adresse, bytes([ligne, masque]))

def ajout_colonne(tps_1, tps_2):
    compteur = 0
    isFull = False

    if tps_1 < tps_2:
        # afficher sur l'oled (gagne un pts)
        if compteur < 9:
            compteur += 1
            afficher_colonnes(matrice_1, compteur)
        elif compteur == 9:
            isFull = True
    elif tps_2 < tps_1:
        # afficher sur l'oled (gagne un pts)
        if compteur < 9:
            compteur += 1
            afficher_colonnes(matrice_1, compteur)
        elif compteur == 9:
            isFull = True
    return isFull
            


# ==========================================
# PROGRAMME PRINCIPAL
# ==========================================


cur_btn_1_state = btn_1.value()
last_btn_1_state = cur_btn_1_state

cur_btn_2_state = btn_2.value()
last_btn_2_state = cur_btn_2_state

buzzer_1.duty_u16(0)
buzzer_2.duty_u16(0)

eteindre_feu()
oled.fill(0)

compteur_j1 = 0
compteur_j2 = 0

try:
 
    while True:
 
        # Attendre que les deux capteurs soient couverts
        attendre_capteurs_couverts()
 
        print("Demarrage du programme")
 
        # Debut
        afficher_oled("On commence !")
        time.sleep(1)
 
        depart_feu()

        if isGreen == True:
            start = time.ticks.ms()

        if cur_btn_1_state != last_btn_1_state and cur_btn_1_state == 0 and isGreen == True:
            elapsed_time_j1 = time.ticks.diff(time.ticks.ms(), start)
        if cur_btn_2_state != last_btn_2_state and cur_btn_2_state == 0 and isGreen == True:
            elapsed_time_j2 = time.ticks.diff(time.ticks.ms(), start)
        
        if elapsed_time_j1 < elapsed_time_j2:
            compteur_j1 += 1
            afficher_oled("Joueur 1 à gagné la partie!")
            

 
        # Buzzer du joueur 1
        # melodie_victoire(buzzer_1, "Joueur 1")
 
        # time.sleep(0.5)
 
        # Buzzer du joueur 2
        # melodie_victoire(buzzer_2, "Joueur 2")
 
        # Fin
        # afficher_oled("Finis !")
        # print("Tests termines")
 
        eteindre_feu()
 
        time.sleep(2)
 
        # Attendre que les capteurs soient decouverts
        attendre_capteurs_decouverts()
 
 
except KeyboardInterrupt:
    print("Programme interrompu")
 
 
finally:
    eteindre_feu()
 
    buzzer_1.duty_u16(0)
    buzzer_2.duty_u16(0)
 
    buzzer_1.deinit()
    buzzer_2.deinit()
 
    oled.fill(0)
    oled.show()
 
    print("Tous les composants sont eteints")