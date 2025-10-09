import customtkinter as ctk
import os
import threading
import time
import sys
import json
from pythonosc.udp_client import SimpleUDPClient
from pythonosc.dispatcher import Dispatcher
from pythonosc import osc_server
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from pathlib import Path
import re


# --------------------------
# OSC Settings
# --------------------------
OSC_IP = "127.0.0.1"
OSC_PORT = 9000
OSC_PORT_RECEIVE = 9001
client = SimpleUDPClient(OSC_IP, OSC_PORT)


# --------------------------
# Determine Export Path from Documents
# --------------------------

documents_folder = Path.home() / "Documents"
EXPORT_PATH = os.path.join(documents_folder, "VRChat", "CameraPaths") + os.sep
temp_json = os.path.join(EXPORT_PATH, "Temp\\temp.json")



# Variables

current_dolly_path = []
export_done = False
export_done_event = threading.Event()


# --------------------------

log_textbox = None

def log_message(msg):
    print(msg)
    if log_textbox:
        log_textbox.insert("end", msg + "\n")
        log_textbox.see("end")


def osc_callback(address, *args):
    if address == "/dolly/Play" and args and args[0] == 1:
        log_message("Dolly plays!")
 

def start_osc_server():
    dispatcher = Dispatcher()
    dispatcher.map("/*", osc_callback)
    server = osc_server.ThreadingOSCUDPServer((OSC_IP, OSC_PORT_RECEIVE), dispatcher)
    log_message(f"Starting OSC server on {OSC_IP}:{OSC_PORT_RECEIVE}")
    server.serve_forever()

def start_osc_server_thread():
    threading.Thread(target=start_osc_server, daemon=True).start()


class ExportFileHandler(FileSystemEventHandler):
    def on_created(self, event):
        global export_done
        if event.src_path.endswith(".json"):
            print(f"New exported path detected: {event.src_path}")
            for attempt in range(10):
                try:
                    os.replace(event.src_path, temp_json)
                    print("Moved and renamed path!")
                    export_done_event.set()
                    # export_done = True
                    return
                except Exception as e:
                    print(f"Error moving exported file: {e}")
                    print(f"This was attempt {attempt}")
                    print("Retrying...")
                    time.sleep(0.2)

            
def wait_for_export(timeout=2):
    # """
    # Start the file monitor, wait until a .json file appears, 
    # then stop monitoring and return True if successful.
    # """
    observer = Observer()
    event_handler = ExportFileHandler()
    observer.schedule(event_handler, path=EXPORT_PATH, recursive=False)
    observer.start()
    print(f"Monitoring {EXPORT_PATH} for new exported files...")

    # Wait for the event or timeout
    success = export_done_event.wait(timeout=timeout)

    # Stop the observer
    observer.stop()
    observer.join()

    if success:
        print("File export detected and handled successfully.")
    else:
        log_message("Timeout waiting for file export. Probably no path in-game, or game not running.")
        

    # Reset the event for next time
    export_done_event.clear()
    return success








def exportPath():
    print("Exporting current ingame path to temp.json!")
    client.send_message("/dolly/Export", True)
    

def importPath():
    print("Importing temp.json into the game!")
    print(temp_json)
    client.send_message("/dolly/Import", temp_json)

def loadPath():
    global current_dolly_path
    with open(temp_json) as f:
        current_dolly_path = json.load(f)
        print("temp.json loaded into python!")

def writePath():
    with open(temp_json, "w") as file:
        file.write(
            json.dumps(current_dolly_path, indent=4)
        )
    print("Written the modified path to temp.json!")
        

# ------------------------------Path adjustion Functions---------------------------------------------------  

def changeIndexPlus():
    exportPath()
    if not wait_for_export():
        return
    loadPath()
    for point in current_dolly_path:
        point["Index"] = point["Index"] + 1
        if point["Index"] == len(current_dolly_path):
            point["Index"] = 0
    log_message("Rotated all the indexes")
    writePath()
    importPath()
    log_message("===========================")

def changeIndexMinus():
    exportPath()
    if not wait_for_export():
        return
    loadPath()
    for point in current_dolly_path:
        if point["Index"] == 0:
            point["Index"] = len(current_dolly_path)
        point["Index"] = point["Index"] - 1
    log_message("Rotated all the indexes")
    writePath()
    importPath()
    log_message("===========================")


def updatePath(operation, property, value, axis = None):
    print("===========================")
    print("Path will be udpated!")
    exportPath()
    if not wait_for_export():
        return
    loadPath()
    log_message(f"Updating {property}: {operation} {value}")
    log_message(f"Example value from Point 0 before: {current_dolly_path[0][property]}")
    for point in current_dolly_path:

        if axis == None:
            if operation == "addition":
                point[property] = point[property] + value

            elif operation == "subtraction":
                point[property] = point[property] - value

            elif operation == "multiplication":
                point[property] = point[property] * value

            elif operation == "division":
                point[property] = point[property] / value

            elif operation == "set":
                point[property] = value

        else:
            if operation == "addition":
                point[property][axis] = point[property][axis] + value

            elif operation == "subtraction":
                point[property][axis] = point[property][axis] - value

            elif operation == "multiplication":
                point[property][axis] = point[property][axis] * value

            elif operation == "division":
                point[property][axis] = point[property][axis] / value

            elif operation == "set":
                point[property][axis] = value

    log_message(f"Example value from Point 0 after: {current_dolly_path[0][property]}")
    writePath()
    importPath()
    log_message("===========================")


def noanchor():
    exportPath()
    if not wait_for_export():
        return
    loadPath()
    if len(current_dolly_path) < 4:
        log_message("Not enough points to duplicate!")
        return
    first_point = current_dolly_path[0]
    last_point = current_dolly_path[-1]
    new_first = first_point.copy()
    new_last = last_point.copy()
    new_first["Index"] = first_point["Index"] - 1
    new_last["Index"] = last_point["Index"] + 1
    current_dolly_path.insert(0, new_first)
    current_dolly_path.append(new_last)
    # Reassign indexes to be sequential
    for idx, point in enumerate(current_dolly_path):
        point["Index"] = idx
    log_message("Duplicated first and last point.")
    writePath()
    importPath()
    log_message("===========================")


# --------------------------
# UI
# --------------------------
root = ctk.CTk()
def UI():
    global log_textbox

    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("dark-blue")


    root.geometry("900x750")
    root.title('Dolly Adjust')



    operations = [
    ("+", "addition"),
    ("-", "subtraction"),
    ("set", "set")
    ]

    # Validation for floats
    def validate_float(text):
        if text == "":
            return True
        return re.match(r"^\d*\.?\d*$", text) is not None

    # Function to increase/decrease the entry value
    def adjust_value(entry_var, step):
        try:
            value = float(entry_var.get())
        except ValueError:
            value = 0.0
        entry_var.set(f"{value + step:.2f}")

    # Function to create a row of buttons with text fields + arrows
    def create_buttons(frame, row, label):
        vcmd = frame.register(validate_float)
        entry_vars = {}

        for col, (symbol, operation) in enumerate(operations):
            # Each entry gets its own variable
            entry_var = ctk.StringVar(value="1.0")


            # Label, what property is being changed
            rowlabel = ctk.CTkLabel(master=frame, 
                                    text=label, 
                                    fg_color="transparent", 
                                    font=("Arial", 14, "bold"), 
                                    anchor="w")
            rowlabel.grid(row=row, column=0, pady=5, padx=5)


            # Frame for one Operation
            operation_frame = ctk.CTkFrame(master=frame, fg_color="transparent")
            operation_frame.grid(row=row, column= 1 + col, pady=10, padx=5)


            # Button
            button = ctk.CTkButton(
                master=operation_frame,
                text=f"{symbol}",
                command=lambda op=operation, ev=entry_var: updatePath(op, label, float(ev.get())),
                width=40,
                height=40,
                font=("Arial", 20, "bold")
            )
            button.grid(row=0, column=0, rowspan=2, pady=1, padx=1)

            # Entry with default 1.0
            entry = ctk.CTkEntry(
                master=operation_frame,
                textvariable=entry_var,
                validate="key",
                validatecommand=(vcmd, "%P"),
                width=40
            )
            entry.grid(row=0, column=1, rowspan=2, sticky="ns")

            # Small up/down buttons
            up_button = ctk.CTkButton(
                master=operation_frame,
                text="▲", width=20, height=12,
                command=lambda v=entry_var: adjust_value(v, 0.1),
                fg_color="#BBBBBB"
            )
            up_button.grid(row=0, column=2, padx=2)

            down_button = ctk.CTkButton(
                master=operation_frame,
                text="▼", width=20, height=12,
                command=lambda v=entry_var: adjust_value(v, -0.1),
                fg_color="#BBBBBB"
            )
            down_button.grid(row=1, column=2, padx=2)

            # Store variable in dictionary for external access if needed
            entry_vars[operation] = entry_var



        return entry_vars


    def create_axis_buttons(row, column, property):

        if property == "Position":
            var = position_var
        else:
            var = rotation_var

        for count, axis in enumerate(["X","Y","Z"]):

            
            label = ctk.CTkLabel(
                master=frame_axis,
                text=axis,
                fg_color="transparent", 
                font=("Arial", 14, "bold"), 
            )
            label.grid(row=row + count, column=column, pady=5, padx=5)

            buttonplus = ctk.CTkButton(
                master=frame_axis,
                text="+",
                command=lambda v=var, ax=axis: updatePath("addition", property, float(v.get()),ax),
                width=40,
                height=40,
                font=("Arial", 20, "bold")
            )
            buttonplus.grid(row=row + count, column=column + 1, pady=5, padx=5)

            buttonminus = ctk.CTkButton(
                master=frame_axis,
                text="-",
                command=lambda v=var, ax=axis: updatePath("subtraction", property, float(v.get()),ax),
                width=40,
                height=40,
                font=("Arial", 20, "bold")
            )
            buttonminus.grid(row=row + count, column=column+ 2, pady=5, padx=5)

    frame_control = ctk.CTkFrame(master=root)
    frame_control.grid(row=0, column=0, pady=5, padx=5)

    label_index = ctk.CTkLabel(master=frame_control, 
                                    text="Index", 
                                    fg_color="transparent", 
                                    font=("Arial", 14, "bold"), 
                                    anchor=ctk.W)
    label_index.grid(row=0, column=0, pady=5, padx=5)

    button_change_index_plus = ctk.CTkButton(master=frame_control, text="+", command=changeIndexPlus, width=40,
                height=40,
                font=("Arial", 20, "bold"))
    button_change_index_plus.grid(row=0, column=1, pady=12,padx=10)

    button_change_index_minus = ctk.CTkButton(master=frame_control, text="-", command=changeIndexMinus, width=40,
                height=40,
                font=("Arial", 20, "bold"))
    button_change_index_minus.grid(row=0, column=2, pady=12,padx=10)


    properties = [
        "FocalDistance",
        "Aperture",
        "LookAtMeXOffset",
        "LookAtMeYOffset",
        "Zoom",
        "Exposure",
        "Speed",
        "Duration",
    ]
    for count, property in enumerate(properties):
        create_buttons(frame_control, row = count + 1, label=property)

    


    btn_duplicate_ends = ctk.CTkButton(master=root, text="Duplicate start and end point", command=noanchor, width=200,
                height=40,
                font=("Arial", 20, "bold"))
    btn_duplicate_ends.grid(row=1, column=0, pady=10,padx=10)

     # Add the log textbox at the bottom
    log_textbox = ctk.CTkTextbox(master=root, width=580, height=120)
    log_textbox.grid(row=2, column=0, pady=5, padx=5)




    # Axis specific Adjustments
    

    frame_axis = ctk.CTkFrame(master=root, width=100, height=100, fg_color="#DADADA")
    frame_axis.grid(row=0, column=1, pady=5, padx=5, sticky="n")
    vcmd = frame_axis.register(validate_float)
    position_var = ctk.StringVar(value="1.0")
    rotation_var = ctk.StringVar(value="10.0")


    label_position_step = ctk.CTkLabel(master=frame_axis, 
                                    text="Position", 
                                    fg_color="transparent", 
                                    font=("Arial", 14, "bold"))
    label_position_step.grid(row=0, column=1, pady=5, padx=5, columnspan=2)

    frame_entry = ctk.CTkFrame(master=frame_axis, fg_color="transparent")
    frame_entry.grid(row=1, column=1, pady=5, padx=5, columnspan=2)


    # POSITION STUFF
    entry_translation_step = ctk.CTkEntry(
        master=frame_entry,
        textvariable=position_var,
        validate="key",
        validatecommand=(vcmd, "%P"),
        width=60
    )
    entry_translation_step.grid(row=0, column=0, rowspan=2, sticky="ns")

    # Small up/down buttons
    up_button = ctk.CTkButton(
        master=frame_entry,
        text="▲", width=20, height=12,
        command=lambda v=position_var: adjust_value(v, 0.1),
        fg_color="#BBBBBB"
    )
    up_button.grid(row=0, column=2, padx=2)

    down_button = ctk.CTkButton(
        master=frame_entry,
        text="▼", width=20, height=12,
        command=lambda v=position_var: adjust_value(v, -0.1),
        fg_color="#BBBBBB"
    )
    down_button.grid(row=1, column=2, padx=2)


    # ROTATION STUFF
    label_rotation_step = ctk.CTkLabel(master=frame_axis, 
                                    text="Rotation", 
                                    fg_color="transparent", 
                                    font=("Arial", 14, "bold"))
    label_rotation_step.grid(row=0, column=4, pady=5, padx=5, columnspan=2)

    frame_entry = ctk.CTkFrame(master=frame_axis, fg_color="transparent")
    frame_entry.grid(row=1, column=4, pady=5, padx=5, columnspan=2)



    entry_rotation_step = ctk.CTkEntry(
        master=frame_entry,
        textvariable=rotation_var,
        validate="key",
        validatecommand=(vcmd, "%P"),
        width=60
    )
    entry_rotation_step.grid(row=0, column=0, rowspan=2, sticky="ns")

    # Small up/down buttons
    up_button = ctk.CTkButton(
        master=frame_entry,
        text="▲", width=20, height=12,
        command=lambda v=rotation_var: adjust_value(v, 1.0),
        fg_color="#BBBBBB"
    )
    up_button.grid(row=0, column=2, padx=2)

    down_button = ctk.CTkButton(
        master=frame_entry,
        text="▼", width=20, height=12,
        command=lambda v=rotation_var: adjust_value(v, -1.0),
        fg_color="#BBBBBB"
    )
    down_button.grid(row=1, column=2, padx=2)

    

    create_axis_buttons(2,0,"Position")



    create_axis_buttons(2,3,"Rotation")

            











if __name__ == "__main__":
    UI()
    start_osc_server_thread()
    root.mainloop()






