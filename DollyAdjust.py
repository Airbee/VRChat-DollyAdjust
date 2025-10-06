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
last_export = ""
export_done = False


# --------------------------


def osc_callback(address, *args):
    if address == "/dolly/Play" and args and args[0] == 1:
        print("Dolly plays!")
 

def start_osc_server():
    dispatcher = Dispatcher()
    dispatcher.map("/*", osc_callback)
    server = osc_server.ThreadingOSCUDPServer((OSC_IP, OSC_PORT_RECEIVE), dispatcher)
    print(f"Starting OSC server on {OSC_IP}:{OSC_PORT_RECEIVE}")
    server.serve_forever()

def start_osc_server_thread():
    threading.Thread(target=start_osc_server, daemon=True).start()


class ExportFileHandler(FileSystemEventHandler):
    def on_created(self, event):
        global last_export, export_done
        if event.src_path.endswith(".json"):
            print(f"New exported path detected: {event.src_path}")
            last_export = event.src_path
            try:
                os.replace(last_export, temp_json)
            except Exception as e:
                print(f"Error moving exported file: {e}")
            print("Moved and renamed path!")
            export_done = True
            time.sleep(1)

def start_file_monitoring():
    observer = Observer()
    event_handler = ExportFileHandler()
    observer.schedule(event_handler, path=EXPORT_PATH, recursive=False)
    observer.start()
    print(f"Monitoring {EXPORT_PATH} for new exported paths...")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()

def start_file_monitoring_thread():
    threading.Thread(target=start_file_monitoring, daemon=True).start()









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
        

def checkIfExportDone():
    global export_done
    while export_done == False:
        print("waiting for export being done")
        print("current status:", export_done)
        time.sleep(0.1)
    export_done = False
            

def changeIndexPlus():
    exportPath()
    checkIfExportDone()
    loadPath()
    for point in current_dolly_path:
        point["Index"] = point["Index"] + 1
        if point["Index"] == len(current_dolly_path):
            point["Index"] = 0
    print("Rotated all the indexes")
    writePath()
    importPath()
    print("===========================")

def changeIndexMinus():
    exportPath()
    checkIfExportDone()
    loadPath()
    for point in current_dolly_path:
        if point["Index"] == 0:
            point["Index"] = len(current_dolly_path)
        point["Index"] = point["Index"] - 1
    print("Rotated all the indexes")
    writePath()
    importPath()
    print("===========================")


def updatePath(operation, property, value, axis = None):
    exportPath()
    # checkIfExportDone()
    loadPath()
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
            print("___________________________")
            print("Point: ", point["Index"])
            print(point[property])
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
            print("___________________________")
            print("Point: ", point["Index"])
            print(point[property][axis])

    print("Rotated all the indexes")
    writePath()
    importPath()
    print("===========================")



# --------------------------
# UI
# --------------------------
root = ctk.CTk()
def UI():

    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("dark-blue")

    
    root.geometry("600x600")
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

    # Example usage
    frame_control = ctk.CTkFrame(master=root)
    frame_control.pack(pady=5, padx=5, expand=True)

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





if __name__ == "__main__":
    UI()
    start_file_monitoring_thread()
    start_osc_server_thread()
    root.mainloop()






