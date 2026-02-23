"""Debug: Check HardwareManager signal types"""
import sys
sys.path.insert(0, r'd:\workspace\WorkTemp\PI6CG18201')
from hardware_manager import HardwareManager

h = HardwareManager()
# Print all signal-like attributes
for attr_name in dir(h):
    if 'connect' in attr_name.lower() or 'signal' in attr_name.lower():
        obj = getattr(h, attr_name)
        print(f"  {attr_name}: {type(obj)}")

print()
print(f"device_connected type: {type(h.device_connected)}")
print(f"device_connected: {h.device_connected}")

# Try raw connect
try:
    def handler(msg):
        print(f"Got: {msg}")
    h.device_connected.connect(handler)
    print("Connect succeeded!")
except Exception as e:
    print(f"Connect failed: {e}")
    # Try without argument
    try:
        h.device_connected[str].connect(handler)
        print("Indexed connect succeeded!")
    except Exception as e2:
        print(f"Indexed connect also failed: {e2}")
