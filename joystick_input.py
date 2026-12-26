"""Read SDL joystick buttons on the Tk main thread."""
import ctypes
import sys
import time
import os


def windows_buttons(devices):
    """Match unique USB vendor/product pairs, never Windows joystick order."""
    if sys.platform != "win32" or not devices:
        return {}
    matches = {}
    for instance, (_, guid, _, _) in devices.items():
        if len(guid) == 32 and guid.startswith("0300"):
            matches.setdefault(guid[8:12] + guid[16:20], []).append(instance)
    if not matches:
        return {}
    try:
        mm = ctypes.WinDLL("winmm")
    except OSError:
        return {}
    caps = ctypes.create_string_buffer(728)  # JOYCAPSW starts with wMid and wPid
    native = {}
    try:
        for index in range(mm.joyGetNumDevs()):
            if mm.joyGetDevCapsW(index, ctypes.byref(caps), ctypes.sizeof(caps)) == 0:
                native.setdefault(caps.raw[:4].hex(), []).append(index)
    except OSError:
        # WinMM is optional. Keep SDL events and button polling available.
        return {}
    readers = {}
    for usb, instances in matches.items():
        if len(instances) != 1 or len(native.get(usb, ())) != 1:
            continue
        # JOYINFOEX has 13 DWORDs. JOY_RETURNBUTTONS requests just the button mask.
        def buttons(index=native[usb][0], info=(ctypes.c_uint32 * 13)(52, 0x80)):
            if mm.joyGetPosEx(index, ctypes.byref(info)) == 0:
                return info[8]
            return None
        readers[instances[0]] = buttons
    return readers


class JoystickInput:
    def __init__(self, pygame, routes):
        self.pygame = pygame
        self.routes = routes
        self.capturing = False
        self.devices = {}
        self.down = set()
        self.last_press = None
        self.ready_at = {}
        self.native = {}
        os.environ["SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS"] = "1"
        pygame.display.init()  # SDL event pumping requires the video subsystem.
        try:
            pygame.joystick.init()
            for index in range(pygame.joystick.get_count()):
                self.add(index)
            self.native = windows_buttons(self.devices)
            # Start with maintained switches already down, including throttle detents.
            pygame.event.pump()
            self.down = self.sample()
        except Exception:
            self.close()
            raise

    def add(self, index):
        try:
            joystick = self.pygame.joystick.Joystick(index)
            instance = joystick.get_instance_id()
            if instance in self.devices:
                return
            guid, name = joystick.get_guid(), joystick.get_name() or "Controller"
            slots = {
                slot for _, device_guid, device_name, slot in self.devices.values()
                if (device_guid, device_name) == (guid, name)
            }
            slot = next(n for n in range(len(slots) + 1) if n not in slots)
        except self.pygame.error:
            # A device may disappear between enumeration and opening it.
            return
        self.devices[instance] = joystick, guid, name, slot
        # Windows can report zero for a few frames before the first HID report.
        self.ready_at[instance] = time.monotonic() + .5

    def describe(self, binding):
        if binding is None:
            return "Unassigned"
        slot = f" #{binding['slot'] + 1}" if binding["slot"] else ""
        label = f"{binding['name']}{slot} / B{binding['button'] + 1}"
        identity = binding["guid"], binding["name"], binding["slot"]
        if not any(device[1:] == identity for device in self.devices.values()):
            label += " (offline)"
        return label

    def sample(self):
        held = set()
        for instance, (stick, _, _, _) in self.devices.items():
            read = self.native.get(instance)
            mask = read() if read else None
            try:
                for button in range(stick.get_numbuttons()):
                    pressed = stick.get_button(button)
                    if mask is not None and button < 32:
                        pressed = pressed or mask & (1 << button)
                    if pressed:
                        held.add((instance, button))
            except self.pygame.error:
                # A removed device may still be in the list until the next pump.
                held.update(key for key in self.down if key[0] == instance)
        return held

    def poll(self):
        p = self.pygame
        before = set(self.devices)
        pressed = []
        taps = set()
        for event in p.event.get():
            if event.type == p.JOYDEVICEADDED:
                self.add(event.device_index)
            elif event.type == p.JOYDEVICEREMOVED:
                device = self.devices.pop(event.instance_id, None)
                if device is not None:
                    self.ready_at.pop(event.instance_id, None)
                    device[0].quit()
            elif event.type == p.JOYBUTTONDOWN:
                key = event.instance_id, event.button
                if key not in self.down and event.instance_id in self.devices:
                    pressed.append(key)
                    self.down.add(key)
                    taps.add(key)
            elif event.type == p.JOYBUTTONUP:
                key = event.instance_id, event.button
                self.down.discard(key)
                taps.discard(key)

        if before != set(self.devices):
            self.native = windows_buttons(self.devices)
        held = self.sample()
        # Sample real state even if no SDL event was delivered. Also preserve
        # quick taps that started and ended between consecutive samples.
        pressed.extend(sorted(held - self.down))
        self.down = held | taps
        for instance, button in pressed:
            if instance not in self.devices or instance not in before:
                continue
            if time.monotonic() < self.ready_at.get(instance, 0):
                continue
            _, guid, name, slot = self.devices[instance]
            self.last_press = dict(guid=guid, name=name, slot=slot, button=button)
            if self.capturing:
                self.capturing = False
                yield "binding", self.last_press
            else:
                action = self.routes.get((guid, name, slot, button))
                if action is not None:
                    yield "action", action

    def close(self):
        self.pygame.joystick.quit()
        self.pygame.display.quit()
