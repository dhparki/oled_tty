# Test/demo routine for oled_tty, DaveP March 26 

from oled_tty import OLED_TTY
from utime import sleep

def main():
    oled = OLED_TTY(sda_pin=4, scl_pin=5, width=128, height=32) # Adjust pins and size as needed
    print(oled)

    try:
        print('Running demo - ^C to exit')

        oled.type('Confessio ab Archipoeta:')
        sleep(2)

        oled.cls()
        while True:
            oled.scroll('Meum est propositum in taberna mori,')
            oled.scroll('ut sint vina proxima morientis ori.')
            oled.scroll('tunc cantabunt letius angelorum chori:')
            oled.scroll('"Sit Deus propitius huic potatori."')
            sleep(10)
            oled.marquee("Salve, Mundus!", border=True)
    finally:
        print('Quit')
        oled.cleanup()

if __name__== "__main__":
    main()
