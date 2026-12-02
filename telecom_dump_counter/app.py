import os
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from .processor import detect_required_columns, load_distinct_values, process_csv


class TGCounter:
    def __init__(self, root):
        self.root = root
        self.root.title("Dump TG/Taker Counter")
        self.root.geometry("800x820")
        self.root.resizable(False, False)

        self.events = queue.Queue()
        self.processing = False
        self.loading_values = False
        self.headers = []

        self.input_file = tk.StringVar()
        self.output_file = tk.StringVar()
        self.filter_field = tk.StringVar()
        self.progress = tk.DoubleVar()

        self.create_interface()
        self.root.after(100, self.process_events)

    def create_interface(self):
        main = ttk.Frame(self.root, padding=20)
        main.pack(fill="both", expand=True)

        ttk.Label(main, text="Dump TG/Taker Counter",
                  font=("Calibri", 19, "bold")).pack(pady=(0, 20))

        ttk.Label(main, text="Input CSV File",
                  font=("Arial", 10, "bold")).pack(anchor="w")

        row1 = ttk.Frame(main)
        row1.pack(fill="x", pady=5)
        ttk.Entry(row1, textvariable=self.input_file, width=75).pack(
            side="left", padx=(0, 5))
        ttk.Button(row1, text="Browse", command=self.browse_input).pack(side="left")

        ttk.Label(main, text="Filter Field (Header + Index)",
                  font=("Arial", 10, "bold")).pack(anchor="w", pady=(15, 5))

        self.field_dropdown = ttk.Combobox(
            main, textvariable=self.filter_field, state="readonly", width=65)
        self.field_dropdown["values"] = []
        self.field_dropdown.pack(anchor="w")
        self.field_dropdown.bind("<<ComboboxSelected>>", self.on_filter_field_change)

        self.lookup_button = ttk.Button(
            main, text="Distinct Value Lookup", command=self.load_filter_values)
        self.lookup_button.pack(anchor="w", pady=(8, 0))

        ttk.Label(
            main,
            text="Lookup Results (Optional - select one or more; use Ctrl/Shift)",
            font=("Arial", 10, "bold")
        ).pack(anchor="w", pady=(12, 5))

        values_frame = ttk.Frame(main)
        values_frame.pack(fill="x", anchor="w")
        self.value_listbox = tk.Listbox(
            values_frame, selectmode=tk.EXTENDED, exportselection=False,
            height=7, width=90)
        self.value_listbox.pack(side="left", fill="x", expand=True)
        value_scrollbar = ttk.Scrollbar(
            values_frame, orient="vertical", command=self.value_listbox.yview)
        value_scrollbar.pack(side="right", fill="y")
        self.value_listbox.config(yscrollcommand=value_scrollbar.set)
        self.value_listbox.insert(
            tk.END, "Use Distinct Value Lookup or enter values below")
        self.value_listbox.config(state="disabled")

        ttk.Label(
            main,
            text="Manual Filter Values (Optional - one value per line; skips lookup)",
            font=("Arial", 10, "bold")
        ).pack(anchor="w", pady=(10, 5))

        self.manual_values = tk.Text(main, height=5, width=90, wrap="none")
        self.manual_values.pack(fill="x", anchor="w")

        ttk.Label(main, text="Output File",
                  font=("Arial", 10, "bold")).pack(anchor="w", pady=(15, 5))
        row2 = ttk.Frame(main)
        row2.pack(fill="x", pady=5)
        ttk.Entry(row2, textvariable=self.output_file, width=75).pack(
            side="left", padx=(0, 5))
        ttk.Button(row2, text="Save As", command=self.browse_output).pack(side="left")

        ttk.Label(main, text="Processing Status",
                  font=("Arial", 10, "bold")).pack(anchor="w", pady=(25, 5))
        self.progress_bar = ttk.Progressbar(
            main, variable=self.progress, maximum=100,
            length=700, mode="determinate")
        self.progress_bar.pack(fill="x")

        self.status = ttk.Label(main, text="Ready", font=("Arial", 10))
        self.status.pack(anchor="w", pady=10)
        self.row_status = ttk.Label(main, text="Processed Rows: 0")
        self.row_status.pack(anchor="w")

        self.run_button = tk.Button(
            main, text="START PROCESSING", font=("Arial", 12, "bold"),
            bg="#176B45", fg="white", activebackground="#21875A",
            activeforeground="white", height=2, width=30,
            command=self.start_processing)
        self.run_button.pack(pady=25)

    def browse_input(self):
        path = filedialog.askopenfilename(
            title="Select Input CSV",
            filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")])

        if path:
            try:
                import csv
                with open(path, "r", encoding="utf-8-sig", newline="") as file:
                    headers = next(csv.reader(file), None)

                if not headers:
                    raise ValueError("The input CSV is empty or has no header row.")
                detect_required_columns(headers)

                self.headers = headers
                self.input_file.set(path)
                self.field_dropdown["values"] = [
                    f"{name}  [Index: {i}]" for i, name in enumerate(headers)]
                self.field_dropdown.set("")
                self.lookup_button.config(state="normal")
                self.value_listbox.config(state="normal")
                self.value_listbox.delete(0, tk.END)
                self.value_listbox.insert(
                    tk.END,
                    "Select a filter field, then click Distinct Value Lookup - "
                    "or enter values manually below.")
                self.value_listbox.config(state="disabled")
                self.manual_values.delete("1.0", tk.END)
                self.status.config(text="CSV headers loaded. Select a filter field.")
                self.row_status.config(text="No distinct-value scan has been started.")

                if not self.output_file.get():
                    self.output_file.set(os.path.splitext(path)[0] + "_Count_Summary.txt")

            except Exception as error:
                self.headers = []
                self.field_dropdown["values"] = []
                self.field_dropdown.set("")
                self.manual_values.delete("1.0", tk.END)
                self.value_listbox.config(state="normal")
                self.value_listbox.delete(0, tk.END)
                self.value_listbox.config(state="disabled")
                messagebox.showerror("Input CSV Error", str(error))

    def on_filter_field_change(self, event=None):
        if self.loading_values or self.processing:
            return
        self.value_listbox.config(state="normal")
        self.value_listbox.delete(0, tk.END)
        self.value_listbox.insert(
            tk.END, "Click Distinct Value Lookup, or enter filter values manually below.")
        self.value_listbox.config(state="disabled")
        self.status.config(text="Filter field selected. Lookup is optional.")
        self.row_status.config(
            text="You can enter values manually and start without lookup.")

    def load_filter_values(self):
        if self.loading_values or self.processing:
            return
        input_path = self.input_file.get()
        selected = self.field_dropdown.current()

        if not input_path or not os.path.isfile(input_path):
            messagebox.showerror("Error", "Please select an input CSV file first.")
            return
        if selected < 0:
            messagebox.showwarning(
                "Select Filter Field", "Please select the field to look up first.")
            return

        self.loading_values = True
        self.value_listbox.config(state="normal")
        self.value_listbox.delete(0, tk.END)
        self.value_listbox.insert(tk.END, "Loading available values...")
        self.value_listbox.config(state="disabled")
        self.field_dropdown.config(state="disabled")
        self.lookup_button.config(state="disabled")
        self.status.config(text="Reading available filter values...")
        self.row_status.config(text="Please wait while distinct values are prepared.")

        threading.Thread(
            target=self.filter_values_worker, args=(input_path, selected),
            daemon=True).start()

    def filter_values_worker(self, input_path, filter_index):
        try:
            values = load_distinct_values(input_path, filter_index)
            self.events.put(("values_loaded", values, len(values)))
        except Exception as error:
            self.events.put(("values_error", str(error)))

    def browse_output(self):
        path = filedialog.asksaveasfilename(
            title="Save Output File", defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv")])
        if path:
            self.output_file.set(path)

    def start_processing(self):
        if self.processing:
            return

        input_path = self.input_file.get()
        output_path = self.output_file.get()

        if not input_path or not os.path.isfile(input_path):
            messagebox.showerror("Error", "Please select a valid input CSV file.")
            return
        if not output_path:
            messagebox.showerror("Error", "Please select an output filename.")
            return
        if os.path.abspath(input_path) == os.path.abspath(output_path):
            messagebox.showerror(
                "Error", "Input and output files cannot be the same.")
            return

        selected = self.field_dropdown.current()
        if selected < 0:
            messagebox.showerror("Error", "Please select a filter field.")
            return

        manual_text = self.manual_values.get("1.0", "end-1c")
        manual_values = [line for line in manual_text.splitlines() if line != ""]
        selected_values = [
            self.value_listbox.get(i) for i in self.value_listbox.curselection()]
        selected_values = list(dict.fromkeys(selected_values + manual_values))

        if not selected_values:
            messagebox.showerror(
                "No Filter Values",
                "Either click Distinct Value Lookup and select one or more values, "
                "or enter the values manually, one per line.")
            return
        if self.loading_values:
            messagebox.showwarning(
                "Lookup In Progress",
                "The distinct-value lookup is still running. Wait for it to finish, "
                "or use manual values instead.")
            return

        self.processing = True
        self.progress.set(0)
        self.status.config(text="Initializing...")
        self.row_status.config(text="Processed Rows: 0")
        self.run_button.config(state="disabled", text="PROCESSING...")

        threading.Thread(
            target=self.worker,
            args=(input_path, output_path, selected, selected_values,
                  self.headers[selected]),
            daemon=True).start()

    def worker(self, input_path, output_path, filter_index,
               filter_values, filter_header):
        try:
            result = process_csv(
                input_path, output_path, filter_index, filter_values,
                filter_header,
                progress_callback=lambda p, r, m: self.events.put(
                    ("progress", p, r, m)),
                status_callback=lambda message: self.events.put(
                    ("status", message)))
            self.events.put(("complete", result))
        except Exception as error:
            self.events.put(("error", str(error),
                             output_path + ".processing.db"))

    def process_events(self):
        try:
            while True:
                event = self.events.get_nowait()
                event_type = event[0]

                if event_type == "progress":
                    _, percentage, processed, matched = event
                    self.progress.set(percentage)
                    self.status.config(text=f"Processing: {percentage:.1f}%")
                    self.row_status.config(
                        text=f"Processed Rows: {processed:,} | "
                             f"Matching Rows: {matched:,}")

                elif event_type == "values_loaded":
                    _, values, count = event
                    self.loading_values = False
                    self.field_dropdown.config(state="readonly")
                    self.lookup_button.config(state="normal")
                    self.value_listbox.config(state="normal")
                    self.value_listbox.delete(0, tk.END)
                    for value in values:
                        self.value_listbox.insert(tk.END, value)
                    self.status.config(
                        text=f"Available filter values loaded: {count:,}")
                    self.row_status.config(
                        text="Select one or more values from the list. "
                             "Use Ctrl/Shift for multiple selection.")
                    if count == 0:
                        self.value_listbox.insert(tk.END, "No non-empty values found")
                        self.value_listbox.config(state="disabled")

                elif event_type == "values_error":
                    _, error = event
                    self.loading_values = False
                    self.field_dropdown.config(state="readonly")
                    self.lookup_button.config(state="normal")
                    self.value_listbox.config(state="normal")
                    self.value_listbox.delete(0, tk.END)
                    self.value_listbox.config(state="disabled")
                    self.status.config(text="Could not load filter values.")
                    messagebox.showerror("Filter Values Error", error)

                elif event_type == "status":
                    self.status.config(text=event[1])

                elif event_type == "complete":
                    result = event[1]
                    self.progress.set(100)
                    self.status.config(text="Processing Completed Successfully.")
                    self.row_status.config(
                        text=f"Processed Rows: {result['processed']:,}")
                    self.processing = False
                    self.run_button.config(
                        state="normal", text="START PROCESSING")
                    messagebox.showinfo(
                        "Completed",
                        "Processing completed successfully!\n\n"
                        f"Total Rows: {result['processed']:,}\n"
                        f"Matching Rows: {result['matched']:,}\n"
                        f"Unique MSISDN Records: {result['unique_takers']:,}\n"
                        "Campaign + Offer + Filter Value Combinations: "
                        f"{result['combinations']:,}\n\n"
                        f"Output:\n{result['output_path']}")

                elif event_type == "error":
                    _, error, db_path = event
                    self.processing = False
                    self.run_button.config(
                        state="normal", text="START PROCESSING")
                    self.status.config(text="Processing Failed.")
                    messagebox.showerror(
                        "Processing Error",
                        error + "\n\nThe temporary database has been retained "
                        "for diagnosis:\n" + db_path)

        except queue.Empty:
            pass

        self.root.after(100, self.process_events)
