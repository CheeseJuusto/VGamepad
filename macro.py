# macro.py
import json
import os
import time
import threading
from utils import CONFIG_FILE

loaded_macros = []
current_macro_filename = ""
active_action_callbacks = {}

def get_macro_filename(config_filepath=None):
    if not config_filepath:
        config_filepath = CONFIG_FILE
    dirname, basename = os.path.split(config_filepath)
    macro_basename = f"macro_{basename}"
    return os.path.join(dirname, macro_basename)

def load_macros(config_filepath=None):
    global loaded_macros, current_macro_filename
    current_macro_filename = get_macro_filename(config_filepath)
    
    if os.path.exists(current_macro_filename):
        try:
            with open(current_macro_filename, "r", encoding="utf-8") as f:
                loaded_macros = json.load(f)
                for i, m in enumerate(loaded_macros):
                    if not m.get("id"):
                        m["id"] = f"macro_{time.time()}_{i}"
                return loaded_macros
        except Exception as e:
            print(f"[Macro] Virhe ladattaessa makroja ({current_macro_filename}): {e}")
            loaded_macros = []
            return loaded_macros
    else:
        loaded_macros = []
        return loaded_macros

def save_macros():
    global loaded_macros, current_macro_filename
    if not current_macro_filename:
        current_macro_filename = get_macro_filename()

    try:
        with open(current_macro_filename, "w", encoding="utf-8") as f:
            json.dump(loaded_macros, f, indent=4, ensure_ascii=False)
    except Exception as e:
        print(f"[Macro] Virhe tallennettaessa makroja: {e}")

running_macros = set()
macro_stop_events = {}
toggle_states = {}
macro_active_buttons = {}
macro_active_axes = {}

def set_action_callback(macro_id, callback_func):
    if callback_func is None:
        active_action_callbacks.pop(macro_id, None)
    else:
        active_action_callbacks[macro_id] = callback_func

def stop_macro_execution(macro_id):
    """Pysäyttää aktiivisen makron välittömästi ja vapauttaa vain kyseisen makron aktivoimat resurssit."""
    if macro_id not in running_macros and macro_id not in macro_stop_events:
        return

    if macro_id in macro_stop_events:
        macro_stop_events[macro_id].set()

    import mapper
    import vgamepad as vg
    
    gp = getattr(mapper, "gamepad", None)
    if gp:
        try:
            # Vapautetaan vain napit, jotka tämä makro jätti aktiiviseksi
            if macro_id in macro_active_buttons:
                btn_map_vg = {
                    "A": vg.XUSB_BUTTON.XUSB_GAMEPAD_A, "B": vg.XUSB_BUTTON.XUSB_GAMEPAD_B,
                    "X": vg.XUSB_BUTTON.XUSB_GAMEPAD_X, "Y": vg.XUSB_BUTTON.XUSB_GAMEPAD_Y,
                    "LEFT_SHOULDER": vg.XUSB_BUTTON.XUSB_GAMEPAD_LEFT_SHOULDER, "RIGHT_SHOULDER": vg.XUSB_BUTTON.XUSB_GAMEPAD_RIGHT_SHOULDER,
                    "LEFT_THUMB": vg.XUSB_BUTTON.XUSB_GAMEPAD_LEFT_THUMB, "RIGHT_THUMB": vg.XUSB_BUTTON.XUSB_GAMEPAD_RIGHT_THUMB,
                    "DPAD_UP": vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_UP, "DPAD_DOWN": vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_DOWN,
                    "DPAD_LEFT": vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_LEFT, "DPAD_RIGHT": vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_RIGHT
                }
                for xinput_name in macro_active_buttons[macro_id]:
                    vg_btn = btn_map_vg.get(xinput_name)
                    if vg_btn is not None:
                        gp.release_button(button=vg_btn)
                    mapper.buttons_pressed.discard(xinput_name)
                macro_active_buttons.pop(macro_id, None)

            # Keskitetään vain ne akselit, joita tämä makro on muokannut
            if macro_id in macro_active_axes:
                for axis_name in macro_active_axes[macro_id]:
                    if axis_name == "Left Stick X":
                        gp.left_joystick(x_value=0, y_value=int(mapper.left_stick_state["y"] * 32767))
                        mapper.left_stick_state["x"] = 0.0
                    elif axis_name == "Left Stick Y":
                        gp.left_joystick(x_value=int(mapper.left_stick_state["x"] * 32767), y_value=0)
                        mapper.left_stick_state["y"] = 0.0
                    elif axis_name == "Right Stick X":
                        gp.right_joystick(x_value=0, y_value=int(mapper.right_stick_state["y"] * 32767))
                        mapper.right_stick_state["x"] = 0.0
                    elif axis_name == "Right Stick Y":
                        gp.right_joystick(x_value=int(mapper.right_stick_state["x"] * 32767), y_value=0)
                        mapper.right_stick_state["y"] = 0.0
                macro_active_axes.pop(macro_id, None)

            gp.update()
        except Exception as e:
            print(f"[Macro] Virhe turvanollauksessa: {e}")

    running_macros.discard(macro_id)
    macro_stop_events.pop(macro_id, None)
    if macro_id in active_action_callbacks:
        try:
            active_action_callbacks[macro_id](None)
        except Exception:
            pass

def stop_all_macros():
    """Pysäyttää kaikki käynnissä olevat makrot (esim. emuloinnin sammutuksessa)."""
    for macro_id in list(running_macros):
        stop_macro_execution(macro_id)
    running_macros.clear()
    macro_stop_events.clear()
    toggle_states.clear()

def execute_macro(macro_data, key_released_event=None):
    """Suorittaa makron varmistaen, ettei sama makro käynnisty uudelleen, jos se on jo kesken."""
    import mapper
    import vgamepad as vg

    macro_id = macro_data.get("id")
    if not macro_id:
        macro_id = f"macro_{time.time()}"
        macro_data["id"] = macro_id

    # Sääntö: Yksi makrokäsky ei voi aktivoitua uudelleen, jos se on vielä kesken
    if macro_id in running_macros:
        return None

    playback_mode = macro_data.get("playback_mode", "On Keypress")
    repeat_mode = macro_data.get("repeat_mode", "No Repeat")
    repeat_delay = int(macro_data.get("repeat_delay", 0)) / 1000.0
    repeat_count = int(macro_data.get("repeat_count", 1))
    
    interrupt_previous = mapper.cfg.get("macro_interrupt_previous", False)

    if playback_mode == "Toggle":
        is_active = toggle_states.get(macro_id, False)
        is_active = not is_active
        toggle_states[macro_id] = is_active
        if not is_active:
            stop_macro_execution(macro_id)
            return None

    stop_event = threading.Event()
    macro_stop_events[macro_id] = stop_event

    if interrupt_previous:
        for running_id in list(running_macros):
            if running_id != macro_id:
                stop_macro_execution(running_id)

    def _worker():
        running_macros.add(macro_id)
        try:
            executed_repeats = 0
            while not stop_event.is_set():
                if playback_mode == "While Pressed" and key_released_event and key_released_event.is_set():
                    break

                actions = macro_data.get("actions", [])
                for act_idx, action in enumerate(actions):
                    if stop_event.is_set() or (playback_mode == "While Pressed" and key_released_event and key_released_event.is_set()):
                        break

                    if macro_id in active_action_callbacks:
                        try:
                            active_action_callbacks[macro_id](act_idx)
                        except Exception:
                            pass

                    act_type = action.get("type")

                    if act_type == "delay":
                        secs = int(action.get("seconds", 0))
                        msecs = int(action.get("milliseconds", 0))
                        total_ms = (secs * 1000) + msecs
                        
                        elapsed = 0.0
                        step = 0.02
                        while elapsed < (total_ms / 1000.0):
                            if stop_event.is_set() or (playback_mode == "While Pressed" and key_released_event and key_released_event.is_set()):
                                break
                            time.sleep(step)
                            elapsed += step

                    elif act_type in ("press", "release"):
                        if playback_mode == "While Pressed" and key_released_event and key_released_event.is_set():
                            break
                        target = action.get("target", "cross").lower()
                        btn_map_name = {
                            "cross": "A", "circle": "B", "square": "X", "triangle": "Y",
                            "l1": "LEFT_SHOULDER", "r1": "RIGHT_SHOULDER",
                            "l3": "LEFT_THUMB", "r3": "RIGHT_THUMB",
                            "dpad_up": "DPAD_UP", "dpad_down": "DPAD_DOWN",
                            "dpad_left": "DPAD_LEFT", "dpad_right": "DPAD_RIGHT"
                        }
                        btn_map_vg = {
                            "cross": vg.XUSB_BUTTON.XUSB_GAMEPAD_A, "circle": vg.XUSB_BUTTON.XUSB_GAMEPAD_B,
                            "square": vg.XUSB_BUTTON.XUSB_GAMEPAD_X, "triangle": vg.XUSB_BUTTON.XUSB_GAMEPAD_Y,
                            "l1": vg.XUSB_BUTTON.XUSB_GAMEPAD_LEFT_SHOULDER, "r1": vg.XUSB_BUTTON.XUSB_GAMEPAD_RIGHT_SHOULDER,
                            "l3": vg.XUSB_BUTTON.XUSB_GAMEPAD_LEFT_THUMB, "r3": vg.XUSB_BUTTON.XUSB_GAMEPAD_RIGHT_THUMB,
                            "dpad_up": vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_UP, "dpad_down": vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_DOWN,
                            "dpad_left": vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_LEFT, "dpad_right": vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_RIGHT
                        }
                        xinput_name = btn_map_name.get(target, target.upper())
                        vg_btn = btn_map_vg.get(target)
                        gp = getattr(mapper, "gamepad", None)
                        
                        if gp and vg_btn is not None:
                            try:
                                if act_type == "press":
                                    gp.press_button(button=vg_btn)
                                    mapper.buttons_pressed.add(xinput_name)
                                    macro_active_buttons.setdefault(macro_id, set()).add(xinput_name)
                                else:
                                    gp.release_button(button=vg_btn)
                                    mapper.buttons_pressed.discard(xinput_name)
                                    if macro_id in macro_active_buttons:
                                        macro_active_buttons[macro_id].discard(xinput_name)
                                gp.update()
                            except Exception as e:
                                print(f"[Macro] Virhe ViGEm-ohjaimessa: {e}")

                    elif act_type == "axis":
                        if playback_mode == "While Pressed" and key_released_event and key_released_event.is_set():
                            break
                        axis_name = action.get("axis", "Left Stick X")
                        direction = action.get("direction", "Right")
                        percent = float(action.get("percent", 100.0)) / 100.0
                        
                        macro_active_axes.setdefault(macro_id, set()).add(axis_name)
                        
                        gp = getattr(mapper, "gamepad", None)
                        if gp:
                            try:
                                if direction == "Center":
                                    val = 0
                                    float_val = 0.0
                                else:
                                    if "X" in axis_name:
                                        val = int(32767 * percent) if direction == "Right" else int(-32768 * percent)
                                        float_val = 1.0 * percent if direction == "Right" else -1.0 * percent
                                    else:
                                        val = int(32767 * percent) if direction == "Up" else int(-32768 * percent)
                                        float_val = 1.0 * percent if direction == "Up" else -1.0 * percent

                                if axis_name == "Left Stick X":
                                    gp.left_joystick(x_value=val, y_value=int(mapper.left_stick_state["y"] * 32767))
                                    mapper.left_stick_state["x"] = float_val
                                elif axis_name == "Left Stick Y":
                                    gp.left_joystick(x_value=int(mapper.left_stick_state["x"] * 32767), y_value=val)
                                    mapper.left_stick_state["y"] = float_val
                                elif axis_name == "Right Stick X":
                                    gp.right_joystick(x_value=val, y_value=int(mapper.right_stick_state["y"] * 32767))
                                    mapper.right_stick_state["x"] = float_val
                                elif axis_name == "Right Stick Y":
                                    gp.right_joystick(x_value=int(mapper.right_stick_state["x"] * 32767), y_value=val)
                                    mapper.right_stick_state["y"] = float_val
                                
                                gp.update()
                            except Exception as e:
                                print(f"[Macro] Virhe akselin käsittelyssä: {e}")

                if stop_event.is_set() or (playback_mode == "While Pressed" and key_released_event and key_released_event.is_set()):
                    break

                executed_repeats += 1

                if repeat_mode == "No Repeat" or (playback_mode == "Toggle" and not toggle_states.get(macro_id, False)):
                    break
                
                if repeat_mode == "Repeat" and executed_repeats >= repeat_count:
                    break

                if repeat_delay > 0:
                    elapsed = 0.0
                    while elapsed < repeat_delay:
                        if stop_event.is_set() or (playback_mode == "While Pressed" and key_released_event and key_released_event.is_set()):
                            break
                        time.sleep(0.02)
                        elapsed += 0.02
                
                if repeat_mode not in ("Repeat", "Repeat Constantly"):
                    break
        finally:
            stop_macro_execution(macro_id)

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return t

pending_release_macros = {}
active_while_pressed = {}

def check_and_trigger_macros(keyname, event_type="press"):
    """Käsittelee näppäimen painallukset ja vapautukset tarkan Playback Mode -logiikan mukaan."""
    from mapper import cfg
    if not cfg.get("emulation_enabled", True):
        return False

    triggered = False
    for m in loaded_macros:
        if m.get("bind_key", "").lower() == keyname.lower():
            mode = m.get("playback_mode", "On Keypress")
            macro_id = m.get("id")

            if event_type == "press":
                if mode in ("On Keypress", "Toggle", "Repeat Constantly"):
                    # Estetään käynnistys, jos makro on jo kesken
                    if macro_id not in running_macros:
                        execute_macro(m)
                        triggered = True
                elif mode == "While Pressed":
                    if macro_id not in running_macros:
                        ev = threading.Event()
                        active_while_pressed[macro_id] = ev
                        execute_macro(m, key_released_event=ev)
                        triggered = True
                elif mode == "On Release":
                    # On Release ei saa tehdä mitään painalluksessa, tallennetaan vain odottamaan
                    pending_release_macros[macro_id] = m
                    triggered = True

            elif event_type == "release":
                if mode == "While Pressed":
                    if macro_id in active_while_pressed:
                        active_while_pressed[macro_id].set()
                        stop_macro_execution(macro_id)  # Pysäyttää heti ja nollaa vain tarvittavat
                        active_while_pressed.pop(macro_id, None)
                        triggered = True
                elif mode == "On Release":
                    # On Release laukeaa VAIN silloin kun nappi nostetaan
                    if macro_id in pending_release_macros:
                        if macro_id not in running_macros:
                            execute_macro(pending_release_macros[macro_id])
                        pending_release_macros.pop(macro_id, None)
                        triggered = True

    return triggered