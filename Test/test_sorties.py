from machine import Pin, PWM
import time
from pins import Pins
 
# Configuration des DEL du feu tricolore
led_rouge = Pin(Pins.D5, Pin.OUT)
led_jaune = Pin(Pins.D6, Pin.OUT)
led_verte = Pin(Pins.D7, Pin.OUT)
 
# Configuration des buzzers
buzzer_1 = PWM(Pin(Pins.D10))
buzzer_2 = PWM(Pin(Pins.D11))
 
buzzer_1.freq(1000)
buzzer_2.freq(1000)
 
# Eteindre toutes les DEL
def eteindre_feu():
    led_rouge.value(0)
    led_jaune.value(0)
    led_verte.value(0)
 
# Tester le feu tricolore
def tester_feu():
    print("Test du feu tricolore")
 
    eteindre_feu()
 
    print("ROUGE")
    led_rouge.value(1)
    time.sleep(2)
 
    eteindre_feu()
 
    print("JAUNE")
    led_jaune.value(1)
    time.sleep(2)
 
    eteindre_feu()
 
    print("VERT")
    led_verte.value(1)
    time.sleep(2)
 
    eteindre_feu()
 
# Tester un buzzer
def tester_buzzer(buzzer, nom, frequence):
    print("Test :", nom)
 
    buzzer.freq(frequence)
    buzzer.duty(512)
 
    time.sleep(1)
 
    buzzer.duty(0)
    time.sleep(0.5)
 
# Programme principal
try:
    while True:
 
        # Test du feu tricolore
        tester_feu()
 
        # Test du buzzer du joueur 1
        tester_buzzer(buzzer_1, "Buzzer J1", 400)
 
        # Test du buzzer du joueur 2
        tester_buzzer(buzzer_2, "Buzzer J2", 500)
 
        print("Cycle de test termine")
        time.sleep(2)
 
except KeyboardInterrupt:
    print("Test interrompu")
 
finally:
    # Tout eteindre a la fin
    eteindre_feu()
 
    buzzer_1.duty(0)
    buzzer_2.duty(0)
 
    buzzer_1.deinit()
    buzzer_2.deinit()