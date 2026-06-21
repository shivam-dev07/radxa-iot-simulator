#!/usr/bin/env python3
"""
Radxa Cubie A5E - Fancy LED Blink Pattern
Both LEDs are active-low: 0 = ON, 1 = OFF
"""

import os
import time
import sys
import signal

LED_BLUE = "/sys/class/leds/radxa:blue:user"
LED_GREEN = "/sys/class/leds/radxa:green:power"

# Save original triggers
orig_blue_trigger = open(f"{LED_BLUE}/trigger").read().strip()
orig_green_trigger = open(f"{LED_GREEN}/trigger").read().strip()
orig_blue_brightness = open(f"{LED_BLUE}/brightness").read().strip()
orig_green_brightness = open(f"{LED_GREEN}/brightness").read().strip()

def led_on(name):
    """Turn LED on (write 0, active-low)"""
    open(f"{LED_BLUE}/brightness", "w").write("0") if name == "blue" else None
    open(f"{LED_GREEN}/brightness", "w").write("0") if name == "green" else None

def led_off(name):
    """Turn LED off (write 1, active-low)"""
    open(f"{LED_BLUE}/brightness", "w").write("1") if name == "blue" else None
    open(f"{LED_GREEN}/brightness", "w").write("1") if name == "green" else None

def both_on():
    led_on("blue")
    led_on("green")

def both_off():
    led_off("blue")
    led_off("green")

def set_all_manual():
    """Set triggers to 'none' for manual control"""
    open(f"{LED_BLUE}/trigger", "w").write("none")
    open(f"{LED_GREEN}/trigger", "w").write("none")
    both_off()

def restore():
    """Restore original settings"""
    open(f"{LED_BLUE}/brightness", "w").write(orig_blue_brightness)
    open(f"{LED_GREEN}/brightness", "w").write(orig_green_brightness)
    open(f"{LED_BLUE}/trigger", "w").write("heartbeat")
    open(f"{LED_GREEN}/trigger", "w").write("default-on")

def cleanup(sig=None, frame=None):
    print("\nRestoring original LED settings...")
    restore()
    sys.exit(0)

signal.signal(signal.SIGINT, cleanup)
signal.signal(signal.SIGTERM, cleanup)

set_all_manual()

print("Blinky pattern started! Press Ctrl+C to stop and restore LEDs.")
time.sleep(0.5)

try:
    while True:
        # ─── Pattern 1: Welcome blink (3 fast blinks both) ───
        for _ in range(3):
            both_on()
            time.sleep(0.1)
            both_off()
            time.sleep(0.1)
        time.sleep(0.3)

        # ─── Pattern 2: Alternating blink (police) ───
        for _ in range(6):
            led_on("blue")
            led_off("green")
            time.sleep(0.15)
            led_off("blue")
            led_on("green")
            time.sleep(0.15)
        both_off()
        time.sleep(0.3)

        # ─── Pattern 3: Count-up / binary counter ───
        for i in range(1, 5):
            for _ in range(i):
                both_on()
                time.sleep(0.08)
                both_off()
                time.sleep(0.08)
            time.sleep(0.3)

        # ─── Pattern 4: Heartbeat (double-tap) ───
        for _ in range(4):
            both_on()
            time.sleep(0.1)
            both_off()
            time.sleep(0.1)
            both_on()
            time.sleep(0.1)
            both_off()
            time.sleep(0.5)

        # ─── Pattern 5: One chases the other ───
        for _ in range(3):
            # blue runs left-to-right (flash effect)
            for _ in range(2):
                led_on("blue")
                led_off("green")
                time.sleep(0.12)
                led_off("blue")
                led_on("green")
                time.sleep(0.12)
            # green runs right-to-left
            for _ in range(2):
                led_on("green")
                led_off("blue")
                time.sleep(0.12)
                led_off("green")
                led_on("blue")
                time.sleep(0.12)
        both_off()
        time.sleep(0.5)

        # ─── Pattern 6: Finale — strobe fade ───
        # Simulate fade with varying on/off ratios
        for duty in [0.02, 0.05, 0.1, 0.2, 0.3, 0.2, 0.1, 0.05, 0.02]:
            both_on()
            time.sleep(duty)
            both_off()
            time.sleep(0.06 - min(duty, 0.04))
        time.sleep(0.4)

except KeyboardInterrupt:
    cleanup()
