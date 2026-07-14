""" oled_tty extends SSD1306_I2C with type function with word-wrap, DaveP V0.1 Dec 25
    Dave Parkinson, dhparki@outlook.com
    Requires https://github.com/micropython/micropython-lib/blob/master/micropython/drivers/display/ssd1306/ssd1306.py
    V0,2 Added smooth-scroll Feb 26
    V0.3 Added big text, reverse and marquee Feb 26
    V0.4 First Git version March 26
"""

from machine import Pin, I2C, Timer
from ssd1306 import SSD1306_I2C
import framebuf

# Our buffer used by Marquee
class _OurBuffer(framebuf.FrameBuffer):
    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.buffer = bytearray(width * height // 8)
        super().__init__(self.buffer, width, height, framebuf.MONO_VLSB)

class OLED_TTY(SSD1306_I2C):
    """OLED_TTY(sda_pin, scl_pin, width, height, speed=10, bufsize=20) - 
       OLED display with type function with word-wrap, smooth-scroll, big text, reverse text, and marquee.
       sda_pin and scl_pin are GPIO pins, width and height are in pixels.  
       speed is scroll speed in pixels per second, bufsize is max lines to buffer while scrolling."""

    _CHAR_WIDTH = 8     # Fixed!
    _CHAR_HEIGHT = 8
    
    # Constructor
    def __init__(self, sda_pin, scl_pin, width, height, speed=10, bufsize=20):
        self.width = width
        self.height = height
        self._cols = width // self._CHAR_WIDTH
        self._rows = height // self._CHAR_HEIGHT
        self._lines = []
        self._offy = 0
        self._scrolling = False
        self._max_lines = bufsize
        self._marq_scrolling = False

        i2c = I2C(0, sda=Pin(sda_pin, pull=Pin.PULL_UP), scl=Pin(scl_pin, pull=Pin.PULL_UP))
        super().__init__(width, height, i2c)

        self._scroll_timer = Timer(-1, period=1000//speed, mode=Timer.PERIODIC, callback=self._on_scroll_timer)
        self._marq_timer = Timer(-1)

    # Destructor.  No __del__ in MicroPython, so DIY!
    def cleanup(self):
        """OLED_TTY cleanup() - call when finished to stop timers and clear display."""
        self._scroll_timer.deinit()
        self._marq_timer.deinit()
        self.cls()

    # String value
    def __str__(self):
        return f'OLED_TTY(rows = {self._rows}, cols = {self._cols})' 

    # Remove whitespace and wrap text - return list of lines
    def _wrap_text(self, txt, width):
        
        #wrap long words over width characters
        def wrap_line():
            nonlocal line
            while len(line) > width:
                result.append(line[0:width])
                line = line[width:]
            

        split = txt.split()     # splits at all whitespace, incuding \n
        result = []; line = ''
        for word in split:
            wrap_line()
            if len(line) + len(word) < width:
                if line:
                    line += " "
                line += word
            else:
                if line:
                    result.append(line)
                line = word

        if line:
            wrap_line()
            result.append(line)
        
        return result
 
    # output given number of lines at given offset
    def _show_lines(self, nlines, yoffset):
        self.fill(0)
        y = 0
        for i in range(nlines):
            self.text(self._lines[i], 0, y-yoffset, 1)
            y += self._CHAR_HEIGHT
        if self._marq_scrolling:    # Marqee may need refresh!
            self._show_marquee()
        self.show()

    # scroll timer is always running
    def _on_scroll_timer(self, timer):
        if self._scrolling:
            self._show_lines(self._rows+1, self._offy)
            self._offy += 1
            if self._offy == self._CHAR_HEIGHT:
                self._lines.pop(0)
                self._offy = 0
                if len(self._lines) == self._rows:
                    self._scrolling = False

    def cls(self):
        """OLED_TTY cls() - clear screen and stop any scrolling or marquee"""
        self._marq_timer.deinit()
        self._marq_scrolling = False
        self._marq_callback = None

        self._scrolling = False
        self._lines = []
        
        self.fill(0)
        self.show()


    def type(self, txt, cls=False):
        """OLED_TTY type(txt, cls=False) - print with word-wrap.  If cls=True, clear screen first."""
        self._scrolling = False
        if cls:
            self._lines = []
        wrap = self._wrap_text(txt, self._cols) if txt else ['']    # Special treatment allows blank lines
        self._lines = (self._lines+wrap)[-self._rows:]
        self._show_lines(min(len(self._lines), self._rows), 0)

    def scroll(self, txt, cls=False):
        """OLED_TTY scroll(txt, cls=False) - scroll text up with word-wrap.  If cls=True, clear screen first."""
        if cls:
            self._scrolling = False
            self._lines = []

        # Start scroll from bottom
        if not self._lines:
            self._lines = [""] * self._rows

        if len(self._lines) > self._max_lines:
            #print('overflow')
            while len(self._lines) > self._rows:
                self._lines.pop()

            self._lines.append('...')

        wrap = self._wrap_text(txt, self._cols) if txt else ['']    # Special treatment allows blank lines
        self._lines += wrap

        if not self._scrolling:
            self._show_lines(min(len(self._lines), self._rows), 0)
            if len(self._lines) > self._rows:
                #print('scroll on')
                self._offy = 0
                self._scrolling = True
        
    # Returns a buffer containing scaled text
    def _scale_text(self, txt, scale):
        # Sneaky binary is_power_of_two checks if just one bit set
        def is_power_of_two(n):
            return n > 0 and (n & (n - 1)) == 0
        
        # Double-up one MONO_VLSB bitmap into another
        def scale_up(out_buf, in_buf):

            # bit-double nybble to byte
            lookup = (0b00000000, 0b00000011, 0b00001100, 0b00001111, 0b00110000, 0b00110011, 0b00111100, 0b00111111,
                      0b11000000, 0b11000011, 0b11001100, 0b11001111, 0b11110000, 0b11110011, 0b11111100, 0b11111111)

            j = 0   # index into out_buf
            k = 0   # counts bytes in an input row
            for c in in_buf.buffer: 
                out_buf.buffer[j+1] = out_buf.buffer[j] = lookup[c & 0x0f]
                out_buf.buffer[j+out_buf.width+1] = out_buf.buffer[j+out_buf.width] = lookup[c >> 4]
                j += 2
                k += 1
                if k == in_buf.width:  # Need extra increment at end of row
                    j += out_buf.width
                    k = 0

        if not is_power_of_two(scale):
            raise ValueError('Marquee scale must be power of two 1, 2, 4, 8...')

        # We are going to alternate buffers...
        bufs = [_OurBuffer(len(txt) * 8, 8), None]
        bufs[0].text(txt, 0, 0, 1)   # Stores original text

        i = 0
        s = 2
        # Keep doubling until we reach desired scale
        while s <= scale:
            bufs[1-i] = _OurBuffer(len(txt)*8*s, 8*s) 
            scale_up(bufs[1-i], bufs[i])
            i = 1-i
            s = s*2

        return bufs[i]

    # Invert a buffer
    def _invert(self, buf):
        for i in range(len(buf.buffer)):
            buf.buffer[i] ^= 0xFF

    def big_text(self, txt, x, y, scale = 2, rvs = False):
        """OLED_TTY big_text(txt, x, y, scale = 2, rvs = False) - 
           draw text at x,y with given scale (power of 2) and reverse video if rvs=True"""
        buf = self._scale_text(txt, scale)
        if rvs:
            self._invert(buf)
        self.blit(buf, x, y)

    def marquee(self, txt, scale = 2, speed = 50, top = None, border = False, callback = None):
        """OLED_TTY marquee(txt, scale = 2, speed = 50, top = None, border = False, callback = None) - 
           scroll text across display at given scale (power of 2) and speed (pixels per second). 
           Top = vertical position in pixels, default is half way up display.  
           If border=True, draw border around marquee.  
           If callback provided, call with no parameters when marquee finished."""

        buf = self._scale_text(txt, scale)

        # Default position is half way up display
        if top == None:
            top = (self.height - buf.height) // 2        
        
        self._marq_top = top
        self._marq_buffer = buf
        self._marq_x = self.width 
        self._marq_border = border 
        self._marq_callback = callback  

        self._marq_scrolling = True
        self._marq_timer.init(period=1000//speed, mode=Timer.PERIODIC, callback=self._on_marq_timer)

    def _on_marq_timer(self, timer):
        self._marq_x -= 1
        if self._marq_x == -self._marq_buffer.width:    # Marqee finished?
                
            self._marq_timer.deinit()
            self._marq_scrolling = False

            # Restore background - will be done on next irq if scrolling
            if not self._scrolling:
                self._show_lines(min(len(self._lines), self._rows), 0)

            if self._marq_callback:
                self._marq_callback()
                self._marq_callback = None
        else:
            self._show_marquee()
            self.show()
   
    def _show_marquee(self):
        self.rect(0, self._marq_top, self.width, self._marq_buffer.height, 0, True)  #type: ignore
        if self._marq_border:
            self.rect(-1,  self._marq_top-1, self.width+2, self._marq_buffer.height+2, 1)
        self.blit(self._marq_buffer, self._marq_x, self._marq_top)

# Test/demo routine    
def main():
    from utime import sleep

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
