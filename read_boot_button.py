#!/usr/bin/env python3
import struct
import sys
import os

# Open the input event device
event_file = "/dev/input/event0"

# Check if we have access
if not os.access(event_file, os.R_OK):
    print(f"Cannot read {event_file}, trying to set permissions...")
    # Try to make it readable
    ret = os.system(f"sudo chmod 644 {event_file} 2>/dev/null")
    if ret != 0:
        print("Still can't access. Try: sudo chmod 644 /dev/input/event*")
        sys.exit(1)

fd = open(event_file, "rb")
print("Listening for BOOT button presses... (5 second timeout)")
print("Press the BOOT button on your board now!")

import select
import time

start = time.time()
timeout = 8

while time.time() - start < timeout:
    ready, _, _ = select.select([fd], [], [], 0.5)
    if ready:
        data = fd.read(16)
        if len(data) == 16:
            # struct input_event: sec, usec, type, code, value
            sec, usec, ev_type, code, value = struct.unpack('2i4hi', data)
            if ev_type == 1:  # EV_KEY
                key_names = {
                    2: "KEY_1",
                    3: "KEY_2",
                    4: "KEY_3",
                    5: "KEY_4",
                    6: "KEY_5",
                    7: "KEY_6",
                    8: "KEY_7",
                    9: "KEY_8",
                    10: "KEY_9",
                    11: "KEY_0",
                    103: "KEY_UP",
                    105: "KEY_LEFT",
                    106: "KEY_RIGHT",
                    108: "KEY_DOWN",
                    28: "KEY_ENTER",
                    57: "KEY_SPACE",
                    1: "KEY_ESC",
                    116: "KEY_POWER",
                }
                key_name = key_names.get(code, f"KEY_{code}")
                action = "PRESSED" if value == 1 else "RELEASED" if value == 0 else "REPEAT"
                print(f"[BOOT BUTTON] {action}: {key_name} (code={code})")
                if value == 1:  # First press event
                    print(f"\n  --> Detected key code {code}!")
    else:
        # print a dot to show we're waiting
        print(".", end="", flush=True)

print("\n\nDone listening.")
fd.close()
