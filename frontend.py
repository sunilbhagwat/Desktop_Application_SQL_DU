import tkinter as tk
from tkinter import ttk, messagebox
from tkinter import filedialog, messagebox
from tkinter.scrolledtext import ScrolledText
import customtkinter as ctk
import pyodbc
from sqlalchemy import create_engine, inspect, text
import sqlite3
import pandas as pd
import os
from datetime import datetime
import threading
import time
from pathlib import Path
import ctypes
ctypes.windll.shcore.SetProcessDpiAwareness(1)


# Initialize CustomTkinter appearance
ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

# Backend functions
def init_db():
    conn = sqlite3.connect("servers.db")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS servers (
            name TEXT PRIMARY KEY,
            server TEXT,
            username TEXT,
            password TEXT,
            database TEXT,
            schema TEXT
        )
    """)
    conn.commit()
    conn.close()

def save_server_details(name, server, username, password, database, schema):
    conn = sqlite3.connect("servers.db")
    cursor = conn.cursor()
    cursor.execute("REPLACE INTO servers VALUES (?, ?, ?, ?, ?, ?)",
                   (name, server, username, password, database, schema))
    conn.commit()
    conn.close()

def get_saved_servers():
    conn = sqlite3.connect("servers.db")
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM servers")
    servers = [row[0] for row in cursor.fetchall()]
    conn.close()
    return servers

def get_server_details(name):
    conn = sqlite3.connect("servers.db")
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM servers WHERE name=?", (name,))
    row = cursor.fetchone()
    conn.close()
    return row

    
def connect_to_sql_server(server, username, password, database, schema=None):
    """Attempt to connect to the SQL Server."""
    try:
        engine = create_engine(f'mssql+pyodbc://{username}:{password}@{server}/{database}?driver=ODBC+Driver+17+for+SQL+Server',#SQL+Server+Native+Client+11.0
                echo=False, fast_executemany=True)
        return True, engine
    except Exception as e:
        return False, str(e)

def fetch_schemas(connection):
    try:
        # Create inspector
        inspector = inspect(connection)

        # Get list of schemas
        schemas = inspector.get_schema_names()

        user_schemas = [s for s in schemas if s not in ('sys', 'INFORMATION_SCHEMA')]

        return user_schemas

    except Exception as e:
        messagebox.showerror("Schema Error", str(e))
        return []
    
def fetch_databases(engine):
    
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT name FROM sys.databases"))
            return [row[0] for row in result]

    except Exception as e:
        messagebox.showerror("Database Error", str(e))
        return []

def fetch_tables(connection, schema):
    try:
        
        inspector = inspect(connection)
        return inspector.get_table_names(schema=schema)
    except Exception as e:
        messagebox.showerror("Schema Error", str(e))
        return []

def read_file(file_path):
    try:
        if file_path.endswith(".csv"):
            df = pd.read_csv(file_path)
        elif file_path.endswith(".xlsx"):
            df = pd.read_excel(file_path)
        else:
            return None, "Unsupported file type"
        return df, None
    except Exception as e:
        return None, str(e)

def get_tables(engine, schema):
    try:
        inspector = inspect(engine)
        return inspector.get_table_names(schema=schema)
    except Exception as e:
        return []

def preview_table(engine, schema, table_name):
    try:
        with engine.connect() as conn:
            result = conn.execute(text(f"SELECT TOP 5 * FROM {schema}.{table_name}"))
            df = pd.DataFrame(result.fetchall(), columns=result.keys())
            return df
    except Exception as e:
        return pd.DataFrame()
    


# Main App
class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("SQL Server Login")
        #self.geometry("1000x600")
        self.after(100, lambda: self.geometry("1000x600"))
        init_db()
        self.connection = None
        self.connected_name = ""
        self.init_login_page()

    def init_login_page(self):
        for widget in self.winfo_children():
            widget.destroy()

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Left pane
        #self.left_frame = ctk.CTkFrame(self)
        #self.left_frame.grid(row=0, column=0, sticky="ns", padx=1, pady=1)
        #self.left_frame.grid_rowconfigure(1, weight=1)

        # Left pane
        self.left_frame = ctk.CTkFrame(self, width = 180)
        self.left_frame.grid(row=0, column=0, sticky="ns", padx=5, pady=5)
        self.left_frame.grid_columnconfigure(0, weight=0)

        left_label = ctk.CTkLabel(self.left_frame, text="Saved Servers", font=("Arial", 18))
        left_label.grid(row=0, column=0, padx=10, pady=10)

        self.server_listbox = tk.Listbox(self.left_frame, height=20, font=("Arial", 10))
        self.server_listbox.grid(row=1, column=0, padx=10, pady=10, sticky="ns")
        self.server_listbox.bind("<<ListboxSelect>>", self.load_server_details)

        self.refresh_server_list()

        # Right pane
        self.right_frame = ctk.CTkFrame(self)
        self.right_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)
        self.right_frame.grid_columnconfigure(1, weight=1)

        heading = ctk.CTkLabel(self.right_frame, text="SQL Server Login", font=("Arial", 24))
        heading.grid(row=0, column=0, columnspan=2, pady=10)

        self.entries = {}
        fields = ["Server Name", "Username", "Password", "Database", "Schema (Optional)"]
        for i, field in enumerate(fields):
            label = ctk.CTkLabel(self.right_frame, text=field)
            label.grid(row=i+1, column=0, sticky="e", padx=10, pady=5)
            entry = ctk.CTkEntry(self.right_frame, show="*" if "Password" in field else "")
            entry.grid(row=i+1, column=1, sticky="ew", padx=10, pady=5)
            self.entries[field] = entry

        self.save_var = tk.BooleanVar()
        self.save_checkbox = ctk.CTkCheckBox(self.right_frame, text="Save Server Details", variable=self.save_var)
        self.save_checkbox.grid(row=6, column=0, columnspan=2, pady=5)

        self.save_name_entry = ctk.CTkEntry(self.right_frame, placeholder_text="Name to Save As")
        self.save_name_entry.grid(row=7, column=0, columnspan=2, sticky="ew", padx=10, pady=5)

        connect_button = ctk.CTkButton(self.right_frame, text="Connect", command=self.connect_to_server)
        connect_button.grid(row=8, column=0, columnspan=2, pady=10)

    def refresh_server_list(self):
        self.server_listbox.delete(0, tk.END)
        for name in get_saved_servers():
            self.server_listbox.insert(tk.END, name)

    def load_server_details(self, event):
        selection = self.server_listbox.curselection()
        if selection:
            name = self.server_listbox.get(selection[0])
            details = get_server_details(name)
            if details:
                self.entries["Server Name"].delete(0, tk.END)
                self.entries["Server Name"].insert(0, details[1])
                self.entries["Username"].delete(0, tk.END)
                self.entries["Username"].insert(0, details[2])
                self.entries["Password"].delete(0, tk.END)
                self.entries["Password"].insert(0, details[3])
                self.entries["Database"].delete(0, tk.END)
                self.entries["Database"].insert(0, details[4])
                self.entries["Schema (Optional)"].delete(0, tk.END)
                self.entries["Schema (Optional)"].insert(0, details[5])
                self.save_name_entry.delete(0, tk.END)
                self.save_name_entry.insert(0, details[0])

    def connect_to_server(self):
        server = self.entries["Server Name"].get()
        username = self.entries["Username"].get()
        password = self.entries["Password"].get()
        database = self.entries["Database"].get()
        schema = self.entries["Schema (Optional)"].get()
        save_name = self.save_name_entry.get()

        conn, engine = connect_to_sql_server(server, username, password, database, schema)
        if conn:
            self.connection = engine
            self.connected_name = save_name
            if self.save_var.get() and save_name:
                save_server_details(save_name, server, username, password, database, schema)
                self.refresh_server_list()

           
            self.entered_schema = (schema or 'dbo')
            
            self.init_home_page()

    def init_home_page(self):
        for widget in self.winfo_children():
            widget.destroy()

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Left pane
        self.left_frame = ctk.CTkFrame(self)
        self.left_frame.grid(row=0, column=0, sticky="ns", padx=10, pady=10)
        self.left_frame.grid_columnconfigure(0, weight=0)

        left_label = ctk.CTkLabel(self.left_frame, text="Connection Details", font=("Arial", 18))
        left_label.grid(row=0, column=0, pady=10)

        connected_label = ctk.CTkLabel(self.left_frame, text=f"Connected: {self.connected_name}")
        connected_label.grid(row=1, column=0, pady=5)

        #server_label = ctk.CTkLabel(self.left_frame, text="Server Name:")
        #server_label.grid(row=2, column=0, pady=5)
        #server_name_label = ctk.CTkLabel(self.left_frame, text=self.entries["Server Name"].get())
        #server_name_label.grid(row=3, column=0, pady=5)
        
        schema_label = ctk.CTkLabel(self.left_frame, text="Schema:")
        schema_label.grid(row=3, column=0, padx=10, pady=(10, 0))

        schemas = fetch_schemas(self.connection)
        self.schema_dropdown = ctk.CTkOptionMenu(self.left_frame, values=schemas)
        self.schema_dropdown.set(self.entered_schema or "dbo")#(schemas[0] if schemas else "")#(self.entered_schema.get() or (schemas[0] if schemas else ""))
        self.schema_dropdown.grid(row=5, column=0, pady=5)
        

        home_button = ctk.CTkButton(self.left_frame, text="Home Page", command=self.init_home_page)
        home_button.grid(row=8, column=0, padx=10, pady=10, sticky="s")

        disconnect_button = ctk.CTkButton(self.left_frame, text="Disconnect", command=self.init_login_page)
        disconnect_button.grid(row=10, column=0, padx=10, pady=10, sticky="s")

        # Right pane
        self.right_frame = ctk.CTkFrame(self)
        self.right_frame.grid(row=0, column=1, sticky="nsew")
        # Ensure the frame has enough columns and rows
        self.right_frame.grid_columnconfigure((0, 1, 2), weight=1)
        self.right_frame.grid_rowconfigure((0, 1), weight=1)

        # Upload Button (centered in row 0)
        upload_button = ctk.CTkButton(
            self.right_frame,
            text="Upload Data",
            command=self.init_upload_data,
            width=400,
            height=100,
            corner_radius=20
        )
        upload_button.grid(row=0, column=0, padx=(10,5), pady=20)

        # Download Button (centered in row 1)
        download_button = ctk.CTkButton(
            self.right_frame,
            text="Download Data",
            command=self.init_download_data,
            width=400,
            height=100,
            corner_radius=20
        )
        download_button.grid(row=0, column=1, padx=(5,10), pady=20)



    
    def init_upload_data(self):
        for widget in self.winfo_children():
            widget.destroy()

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Left pane
        self.left_frame = ctk.CTkFrame(self)
        self.left_frame.grid(row=0, column=0, sticky="ns", padx=10, pady=10)
        self.left_frame.grid_columnconfigure(0, weight=0)

        left_label = ctk.CTkLabel(self.left_frame, text="Connection Details", font=("Arial", 18))
        left_label.grid(row=0, column=0, pady=10)

        connected_label = ctk.CTkLabel(self.left_frame, text=f"Connected: {self.connected_name}")
        connected_label.grid(row=1, column=0, pady=5)

        #server_label = ctk.CTkLabel(self.left_frame, text="Server Name:")
        #server_label.grid(row=2, column=0, pady=5)
        #server_name_label = ctk.CTkLabel(self.left_frame, text=self.entries["Server Name"].get())
        #server_name_label.grid(row=3, column=0, pady=5)
        
        schema_label = ctk.CTkLabel(self.left_frame, text="Schema:")
        schema_label.grid(row=3, column=0, padx=10, pady=(10, 0))

        schemas = fetch_schemas(self.connection)
        self.schema_dropdown = ctk.CTkOptionMenu(self.left_frame, values=schemas)
        self.schema_dropdown.set(self.entered_schema or "dbo")
        self.schema_dropdown.grid(row=5, column=0, pady=5)


        home_button = ctk.CTkButton(self.left_frame, text="Home Page", command=self.init_home_page)
        home_button.grid(row=8, column=0, padx=10, pady=10, sticky="s")

        disconnect_button = ctk.CTkButton(self.left_frame, text="Disconnect", command=self.init_login_page)
        disconnect_button.grid(row=10, column=0, padx=10, pady=10, sticky="s")

        # Right pane
        self.right_frame = ctk.CTkFrame(self)
        self.right_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)
        self.right_frame.grid_columnconfigure((0, 1), weight=1)

        right_label = ctk.CTkLabel(self.right_frame, text="Upload Data to Table", font=("Arial", 18))
        right_label.grid(row=0, column=0,columnspan=3, pady=10, sticky="n")


        def browse_file():
            global file_path
            f = filedialog.askopenfilename(filetypes=(
                ("Excel/CSV files", ("*.xlsx", "*.xls", "*.csv", "*.CSV")),
                ("Excel files", ("*.xlsx", "*.xls")),
                ("CSV files", ("*.csv", "*.CSV")),
                ))
            if f:
                file_path = f
                file_label.configure(text=f)
                df, error = read_file(file_path)
                if error:
                    messagebox.showerror("Read Error", error)
                else:
                    preview_data(df)

        def preview_data(df: pd.DataFrame):
            preview_box_data.delete("1.0", "end")
            preview_box_data.insert("end", df.head(20))

        browse_btn = ctk.CTkButton(self.right_frame, text="Browse Excel/CSV File", command=browse_file)
        browse_btn.grid(row=1, column=0,columnspan=3, pady=10, sticky="n")

        file_label = ctk.CTkLabel(self.right_frame, text="No file selected")
        file_label.grid(row=2, column=0,columnspan=3, pady=10, sticky="n")

        preview_box_data = ScrolledText(self.right_frame, height=10, width=150)
        preview_box_data.grid(row=3, column=0,columnspan=3, pady=10, sticky="n")
        
        

        def update_mode():
            mode = self.mode_var.get()

            # Clear previous widgets
            for widget in self.dynamic_area.winfo_children():
                widget.destroy()

            if mode == "select":

                def get_table_data(selected_table):
                    try:
                        #self.selected_table = self.tables_dropdown.get()
                        selected_schema = self.schema_dropdown.get()
                        table_query = f"SELECT TOP 20 * FROM {selected_schema}.[{selected_table}]"
                        df = pd.read_sql(table_query, self.connection)

                        preview_table(df)
                        self.upload_button.configure(state="normal")

                    except Exception as error:
                        messagebox.showerror("Read Error", error)

                def preview_table(df: pd.DataFrame):
                    preview_box_table.delete("1.0", "end")
                    preview_box_table.insert("end", df.head(20))

                tables_list = fetch_tables(self.connection, self.schema_dropdown.get())
                self.tables_dropdown = ctk.CTkOptionMenu(self.dynamic_area, values=tables_list, command= get_table_data)
                self.tables_dropdown.set(tables_list[0] or "Select Table")
                self.tables_dropdown.pack(pady=5)#grid(row=0,column=1, pady=5)

                preview_box_table = ScrolledText(self.dynamic_area, height=10, width=150)
                preview_box_table.pack(pady=5)#grid(row=1,column=0,columnspan=3, pady=10, sticky="n")

                def upload_data_to_db():
                    entered_table_name = self.tables_dropdown.get().strip()

                    try:
                        df, error = read_file(file_path)
                        if error:
                            messagebox.showerror("Read Error", error)
                        else:

                            for i in range(1, 6):
                                time.sleep(0.5)  # Simulate work
                                self.upload_progress.set(i * 0.2)  # 20%, 40%, ..., 100%
                            #upload to DB
                            df['app_inserted_by'] = os.getlogin()
                            df['app_inserted_date'] = datetime.now()
                            df.to_sql(entered_table_name, self.connection, schema=self.schema_dropdown.get(), 
                                      if_exists='append', index=False)

                            self.upload_progress.set(1.0)
                            self.upload_check_result.configure(text=f"Data loaded to {entered_table_name}")
                            self.upload_button.configure(state="disabled")

                    except Exception as error:
                        messagebox.ERROR(f"Data Loading Failed. \nError:\n{str(error)}")
                        self.upload_check_result.configure(text=f"Data Failed\nError:{error}")

                def start_upload_thread():
                    self.upload_check_result.configure(text="")
                    self.upload_progress.set(0)
                    threading.Thread(target=upload_data_to_db, daemon=True).start()

                self.upload_button = ctk.CTkButton(self.dynamic_area,text="Upload to Database",
                                                   command=start_upload_thread,state="disabled")  # Initially disabled)
                self.upload_button.pack(pady=5)#grid(row=13,column=0,columnspan=3, pady=10, sticky="n")

                self.upload_progress = ctk.CTkProgressBar(self.dynamic_area, width=300)
                self.upload_progress.set(0)
                self.upload_progress.pack(pady=5)#grid(row=14,column=0,columnspan=3, pady=10, sticky="n")

                self.upload_check_result = ctk.CTkLabel(self.dynamic_area, text="")
                self.upload_check_result.pack(pady=5)#grid(row=15,column=0,columnspan=3, pady=10, sticky="n")



            elif mode == "create":
                # Show entry for new table name
                self.new_table_label = ctk.CTkLabel(self.dynamic_area, text="Enter New Table Name:")
                self.new_table_label.pack(pady=5)

                self.new_table_entry = ctk.CTkEntry(self.dynamic_area, placeholder_text="New table name")
                self.new_table_entry.pack(pady=5)

                def check_table_name_in_db():
                    tables_list = fetch_tables(self.connection, self.schema_dropdown.get())
                    tables_list_lower = [table.lower() for table in tables_list]
                    entered_table_name = self.new_table_entry.get().strip()
                    if not file_path:
                        messagebox.showwarning("Please eselect file to upload.")
                        return
                    if not self.new_table_entry:
                        messagebox.showwarning("Please enter a table name.")
                        return
                    if entered_table_name == "":
                        messagebox.showwarning("Please enter a table name.")
                        return
                    
                    if entered_table_name.lower() in (tables_list_lower):
                        self.table_check_result.configure(text=f"{entered_table_name} already exists.")
                        self.upload_button.configure(state="disabled")

                    if entered_table_name.lower() not in (tables_list_lower):
                        self.table_check_result.configure(text=f"{entered_table_name} is available for creation.") 
                        self.upload_button.configure(state="normal")     

                
                check_button = ctk.CTkButton(self.dynamic_area, text="Check Table Name", command=check_table_name_in_db)
                check_button.pack(pady=5)

                # Label to show result
                self.table_check_result = ctk.CTkLabel(self.dynamic_area, text="")
                self.table_check_result.pack(pady=5)

                def upload_data_to_db():
                    entered_table_name = self.new_table_entry.get().strip()

                    try:
                        df, error = read_file(file_path)
                        if error:
                            messagebox.showerror("Read Error", error)
                        else:

                            for i in range(1, 6):
                                time.sleep(0.5)  # Simulate work
                                self.upload_progress.set(i * 0.2)  # 20%, 40%, ..., 100%
                            #upload to DB
                            df['app_inserted_by'] = os.getlogin()
                            df['app_inserted_date'] = datetime.now()
                            df.to_sql(entered_table_name, self.connection, schema=self.schema_dropdown.get(), 
                                      if_exists='append', index=False)

                            self.upload_progress.set(1.0)
                            self.upload_check_result.configure(text=f"Data loaded to {entered_table_name}")
                            self.upload_button.configure(state="disabled")

                    except Exception as error:
                        messagebox.ERROR(f"Data Loading Failed. \nError:\n{str(error)}")
                        self.upload_check_result.configure(text=f"Data Failed\nError:{error}")

                def start_upload_thread():
                    self.upload_check_result.configure(text="")
                    self.upload_progress.set(0)
                    threading.Thread(target=upload_data_to_db, daemon=True).start()

                self.upload_button = ctk.CTkButton(self.dynamic_area,text="Upload to Database",
                                                   command=start_upload_thread,state="disabled")  # Initially disabled)
                self.upload_button.pack(pady=10)

                self.upload_progress = ctk.CTkProgressBar(self.dynamic_area, width=300)
                self.upload_progress.set(0)
                self.upload_progress.pack(pady=5)

                self.upload_check_result = ctk.CTkLabel(self.dynamic_area, text="")
                self.upload_check_result.pack(pady=5)




        self.mode_var = tk.StringVar(value="select")

        # Radio buttons
        select_table_radio = ctk.CTkRadioButton(self.right_frame, text="Select Table", variable=self.mode_var, value="select", command=update_mode)
        create_table_radio = ctk.CTkRadioButton(self.right_frame, text="Create New Table", variable=self.mode_var, value="create", command=update_mode)

        select_table_radio.grid(row=14, column=0, sticky="w", padx=5, pady=5)
        create_table_radio.grid(row=14, column=1, sticky="w", padx=5, pady=5)

        self.dynamic_area = ctk.CTkFrame(self.right_frame)
        self.dynamic_area.grid(row=15, column=0, columnspan=3, sticky="nsew", padx=5, pady=5)

        

        



    def init_download_data(self):
        for widget in self.winfo_children():
            widget.destroy()

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Left pane
        self.left_frame = ctk.CTkFrame(self)
        self.left_frame.grid(row=0, column=0, sticky="ns", padx=10, pady=10)
        self.left_frame.grid_columnconfigure(0, weight=0)

        left_label = ctk.CTkLabel(self.left_frame, text="Connection Details", font=("Arial", 18))
        left_label.grid(row=0, column=0, pady=10)

        connected_label = ctk.CTkLabel(self.left_frame, text=f"Connected: {self.connected_name}")
        connected_label.grid(row=1, column=0, pady=5)

        #server_label = ctk.CTkLabel(self.left_frame, text="Server Name:")
        #server_label.grid(row=2, column=0, pady=5)
        #server_name_label = ctk.CTkLabel(self.left_frame, text=self.entries["Server Name"].get())
        #server_name_label.grid(row=3, column=0, pady=5)
        

        schema_label = ctk.CTkLabel(self.left_frame, text="Schema:")
        schema_label.grid(row=3, column=0, padx=10, pady=(10, 0))

        schemas = fetch_schemas(self.connection)
        self.schema_dropdown = ctk.CTkOptionMenu(self.left_frame, values=schemas)
        self.schema_dropdown.set(self.entered_schema or "dbo")#(schemas[0] if schemas else "")#(self.entered_schema.get() or (schemas[0] if schemas else ""))
        self.schema_dropdown.grid(row=5, column=0, pady=5)

        home_button = ctk.CTkButton(self.left_frame, text="Home Page", command=self.init_home_page)
        home_button.grid(row=8, column=0, padx=10, pady=10, sticky="s")

        disconnect_button = ctk.CTkButton(self.left_frame, text="Disconnect", command=self.init_login_page)
        disconnect_button.grid(row=10, column=0, padx=10, pady=10, sticky="s")

        # Right pane
        self.right_frame = ctk.CTkFrame(self)
        self.right_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)
        self.right_frame.grid_columnconfigure((0, 1), weight=1)

        right_label = ctk.CTkLabel(self.right_frame, text="Download Data to local", font=("Arial", 18))
        right_label.grid(row=0, column=0, columnspan=3, pady=10, sticky="n")
        ###############################################################################################


        def get_table_data(selected_table):
            try:
                selected_schema = self.schema_dropdown.get()
                query = f"SELECT top 20 * FROM {selected_schema}.[{selected_table}]"
                df = pd.read_sql(query, self.connection)
                preview_table(df)
            except Exception as error:
                messagebox.showerror("Read Error", str(error))

        def preview_table(df: pd.DataFrame):
            self.preview_box_table.delete("1.0", "end")
            self.preview_box_table.insert("end", df.head(20))
            self.download_button.configure(state="normal")  

        # Create dropdown and preview box once
        self.tables_dropdown = ctk.CTkOptionMenu(self.right_frame, values=[], command=get_table_data)
        self.tables_dropdown.set("Select Table")
        self.tables_dropdown.grid(row=1, column=1, pady=5)

        self.preview_box_table = ScrolledText(self.right_frame, height=10, width=150)
        self.preview_box_table.grid(row=2, column=0, columnspan=3, pady=10, sticky="n")

        def refresh_table_list():
            try:
                selected_schema = self.schema_dropdown.get()
                tables_list = fetch_tables(self.connection, selected_schema)

                # Update dropdown values safely
                self.tables_dropdown.configure(values=tables_list)

                if tables_list:
                    self.tables_dropdown.set(tables_list[0])
                    get_table_data(tables_list[0])
                else:
                    self.tables_dropdown.set("Select Table")
                    self.preview_box_table.delete("1.0", "end")
            except Exception as error:
                messagebox.showerror("Refresh Error", str(error))
        
        # Refresh button
        self.refresh_button = ctk.CTkButton(self.right_frame, text="Refresh Table List", command=refresh_table_list)
        self.refresh_button.grid(row=1, column=0, pady=5)

        def download_table_data():
            try:
                selected_schema = self.schema_dropdown.get()
                selected_table = self.tables_dropdown.get()
                query = f"SELECT * FROM {selected_schema}.{selected_table}"
                df = pd.read_sql(query, self.connection)
                datetime_stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                # Save to Downloads folder
                downloads_path = str(Path.home() / "Downloads")
                filename = f"{selected_schema}_{selected_table}_{datetime_stamp}.csv"
                filepath = os.path.join(downloads_path, filename)
                
                for i in range(1, 6):
                    time.sleep(0.5)  # Simulate work
                    self.download_progress.set(i * 0.2)

                df.to_csv(filepath, index=False)
                self.download_progress.set(1.0)
                messagebox.showinfo("Download Complete", f"Data saved to:\n{filepath}")
                self.download_check_result.configure(text=f"Data loaded to {selected_table}")
                self.download_button.configure(state="disabled")

            except Exception as e:
                messagebox.showerror("Download Error", str(e))

        def start_download_thread():
            self.download_check_result.configure(text="")
            self.download_progress.set(0)
            threading.Thread(target=download_table_data, daemon=True).start()

        self.download_button = ctk.CTkButton(self.right_frame, text="Download CSV", state="disabled", 
                                             command=start_download_thread)
        self.download_button.grid(row=3, column=0, columnspan=2, pady=10)

        self.download_progress = ctk.CTkProgressBar(self.right_frame, width=300)
        self.download_progress.set(0)
        self.download_progress.grid(row=4, column=0, columnspan=3, pady=10, sticky="n")

        self.download_check_result = ctk.CTkLabel(self.right_frame, text="")
        self.download_check_result.grid(row=5, column=0, columnspan=3, pady=10, sticky="n")





        

# Run the app
if __name__ == "__main__":
    app = App()
    app.mainloop()

