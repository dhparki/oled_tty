""" oled_tty big_text demo DaveP Feb 26 """

from oled_tty import OLED_TTY
from machine import Timer, RTC
from utime import time, localtime, sleep

def main(scale=2, rvs=False):

    oled = OLED_TTY(sda_pin=4, scl_pin=5, width=128, height=32) # Adjust pins and size as needed`
    print(oled)
    w = 8*8*scale
    h = 8*scale
    x = (oled.width - w) // 2
    y = (oled.height - h) // 2

    def tick(timer):
        oled.fill(0)
        t = localtime(time())
        time_str = "{:02d}:{:02d}:{:02d}".format(t[3], t[4], t[5])
        #print(time_str)
        oled.rect(x-1, y-1, w+2, h+2, 1)
        oled.big_text(time_str, x, y, scale=scale, rvs=rvs)
        oled.show()

    itime = input('Input current time HH:MM:SS: ')
    if itime:
        t = itime.split(':')
        if len(t) == 3:
            rtc = RTC()
            tm = list(rtc.datetime())
            tm[4] = int(t[0])
            tm[5] = int(t[1])
            tm[6] = int(t[2])
            rtc.datetime(tm)

    try:
        print('Running clock - ^C to exit')
        timer = Timer(-1)
        timer.init(freq=1, mode=Timer.PERIODIC, callback=tick)
        while True:
            sleep(3600)
    finally:
        print('Quit')
        timer.deinit()
        oled.cleanup()

if __name__== "__main__":
    main()
