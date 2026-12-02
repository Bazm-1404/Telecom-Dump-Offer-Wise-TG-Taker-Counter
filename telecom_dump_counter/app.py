"""Tkinter interface for the telecom dump counter."""

import csv
import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .processor import (
    ProcessingResult,
    detect_required_columns,
    load_distinct_values,
    process_csv,
)


class TelecomDumpOfferWiseCounter:
    """Desktop interface for filtering dump rows and counting unique takers."""

    BACKGROUND = "#F3F6FA"
    CARD = "#FFFFFF"
    TEXT = "#172B4D"
    MUTED = "#607087"
    ACCENT = "#087F73"

    def __init__(self, root):
        self.root = root
        self.root.title("Telecom Dump Offer-Wise TG & Taker Counter")
        self.root.geometry("1020x900")
        self.root.minsize(860, 760)
        self.root.configure(background=self.BACKGROUND)

        self.events = queue.Queue()
        self.processing = False
        self.loading_values = False
        self.headers = []

        self.input_file = tk.StringVar()
        self.output_file = tk.StringVar()
        self.filter_field = tk.StringVar()
        self.progress = tk.DoubleVar(value=0)

        self._configure_style()
        self._build_interface()
        self.root.after(100, self._process_events)

    def _configure_style(self):
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")

        style.configure("TFrame", background=self.BACKGROUND)
        style.configure("Card.TFrame", background=self.CARD)
        style.configure("Card.TFrame", background=self.CARD)
        style.configure(
            "TLabel",
            background=self.CARD,
            foreground=self.TEXT,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Title.TLabel",
            background=self.BACKGROUND,
            foreground=self.TEXT,
            font=("Segoe UI", 21, "bold"),
        )
        style.configure(
            "Subtitle.TLabel",
            background=self.BACKGROUND,
            foreground=self.MUTED,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Section.TLabel",
            background=self.CARD,
            foreground=self.TEXT,
            font=("Segoe UI", 11, "bold"),
        )
        style.configure(
            "Hint.TLabel",
            background=self.CARD,
            foreground=self.MUTED,
            font=("Segoe UI", 9),
        )
        style.configure(
            "TEntry",
            fieldbackground="#FFFFFF",
            foreground=self.TEXT,
            padding=(8, 7),
        )
        style.configure(
            "TCombobox",
            fieldbackground="#FFFFFF",
            foreground=self.TEXT,
            padding=(7, 6),
        )
        style.configure("TButton", font=("Segoe UI", 9), padding=(12, 8))
        style.configure(
            "Primary.TButton",
            background=self.ACCENT,
            foreground="#FFFFFF",
            font=("Segoe UI", 10, "bold"),
            padding=(18, 11),
        )
        style.map(
            "Primary.TButton",
            background=[("active", "#06695F"), ("disabled", "#A9C6C1")],
            foreground=[("disabled", "#F5F7F7")],
        )
        style.configure(
            "Horizontal.TProgressbar",
            troughcolor="#E4EAF0",
            background=self.ACCENT,
            bordercolor="#E4EAF0",
            lightcolor=self.ACCENT,
            darkcolor=self.ACCENT,
        )

    def _build_interface(self):
        main = ttk.Frame(self.root, padding=(24, 20, 24, 18))
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(3, weight=1)

        header = ttk.Frame(main)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        ttk.Label(
            header,
            text="Telecom Dump Offer-Wise TG & Taker Counter",
            style="Title.TLabel",
        ).pack(anchor="w")
        ttk.Label(
            header,
            text=(
                "Filter a CSV dump and summarize unique MSISDN takers "
                "by campaign, offer, and selected value."
            ),
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(4, 0))

        self._build_input_card(main, row=1)
        self._build_filter_card(main, row=2)
        self._build_value_cards(main, row=3)
        self._build_output_card(main, row=4)
        self._build_status_card(main, row=5)

        footer = ttk.Frame(main)
        footer.grid(row=6, column=0, sticky="ew", pady=(14, 0))
        footer.columnconfigure(0, weight=1)
        ttk.Label(
            footer,
            text="Required CSV columns: MSISDN, Campaign Name, Offer Name",
            style="Subtitle.TLabel",
        ).grid(row=0, column=0, sticky="w")
        self.run_button = ttk.Button(
            footer,
            text="START COUNTING",
            style="Primary.TButton",
            command=self.start_processing,
        )
        self.run_button.grid(row=0, column=1, sticky="e")

    def _card(self, parent, row, column=0, columnspan=1, padx=0, pady=(0, 12)):
        card = ttk.Frame(parent, style="Card.TFrame", padding=16)
        card.grid(
            row=row,
            column=column,
            columnspan=columnspan,
            sticky="nsew",
            padx=padx,
            pady=pady,
        )
        return card

    def _section_heading(self, parent, title, description=None):
        ttk.Label(parent, text=title, style="Section.TLabel").pack(anchor="w")
        if description:
            ttk.Label(
                parent, text=description, style="Hint.TLabel"
            ).pack(anchor="w", pady=(3, 10))
        else:
            ttk.Frame(parent, style="Card.TFrame", height=10).pack()

    def _build_input_card(self, parent, row):
        card = self._card(parent, row)
        self._section_heading(
            card,
            "1. Choose the input CSV",
            "Select a dump containing the required telecom fields.",
        )
        file_row = ttk.Frame(card, style="Card.TFrame")
        file_row.pack(fill="x")
        file_row.columnconfigure(0, weight=1)
        self.input_entry = ttk.Entry(file_row, textvariable=self.input_file)
        self.input_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.browse_input_button = ttk.Button(
            file_row, text="Browse CSV...", command=self.browse_input
        )
        self.browse_input_button.grid(row=0, column=1)

    def _build_filter_card(self, parent, row):
        card = self._card(parent, row)
        self._section_heading(
            card,
            "2. Select a filter field",
            "Choose any column in the CSV, then look up its values or enter them manually.",
        )
        filter_row = ttk.Frame(card, style="Card.TFrame")
        filter_row.pack(fill="x")
        filter_row.columnconfigure(0, weight=1)
        self.field_dropdown = ttk.Combobox(
            filter_row,
            textvariable=self.filter_field,
            state="readonly",
        )
        self.field_dropdown.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.field_dropdown.bind(
            "<<ComboboxSelected>>", self.on_filter_field_change
        )
        self.lookup_button = ttk.Button(
            filter_row,
            text="Load distinct values",
            command=self.load_filter_values,
            state="disabled",
        )
        self.lookup_button.grid(row=0, column=1)

    def _build_value_cards(self, parent, row):
        parent.columnconfigure(0, weight=1, uniform="values")
        parent.columnconfigure(1, weight=1, uniform="values")

        selection = self._card(parent, row, column=0, padx=(0, 6), pady=(0, 12))
        self._section_heading(
            selection,
            "3. Select values",
            "Use Ctrl or Shift to select more than one value.",
        )
        list_frame = ttk.Frame(selection, style="Card.TFrame")
        list_frame.pack(fill="both", expand=True)
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)
        self.value_listbox = tk.Listbox(
            list_frame,
            selectmode=tk.EXTENDED,
            exportselection=False,
            height=8,
            relief="solid",
            borderwidth=1,
            highlightthickness=1,
            highlightbackground="#D8E0E8",
            highlightcolor=self.ACCENT,
            background="#FFFFFF",
            foreground=self.TEXT,
            selectbackground="#CDEBE5",
            selectforeground=self.TEXT,
            font=("Segoe UI", 9),
        )
        self.value_listbox.grid(row=0, column=0, sticky="nsew")
        value_scrollbar = ttk.Scrollbar(
            list_frame, orient="vertical", command=self.value_listbox.yview
        )
        value_scrollbar.grid(row=0, column=1, sticky="ns")
        self.value_listbox.configure(yscrollcommand=value_scrollbar.set)
        self._set_listbox_message("Select a CSV and filter field to begin.")

        manual = self._card(parent, row, column=1, padx=(6, 0), pady=(0, 12))
        self._section_heading(
            manual,
            "Or enter values manually",
            "One value per line. Manual entries can be combined with list selections.",
        )
        text_frame = ttk.Frame(manual, style="Card.TFrame")
        text_frame.pack(fill="both", expand=True)
        text_frame.columnconfigure(0, weight=1)
        text_frame.rowconfigure(0, weight=1)
        self.manual_values = tk.Text(
            text_frame,
            height=8,
            wrap="none",
            relief="solid",
            borderwidth=1,
            highlightthickness=1,
            highlightbackground="#D8E0E8",
            highlightcolor=self.ACCENT,
            background="#FFFFFF",
            foreground=self.TEXT,
            insertbackground=self.TEXT,
            font=("Consolas", 9),
            padx=8,
            pady=8,
        )
        self.manual_values.grid(row=0, column=0, sticky="nsew")
        manual_scrollbar = ttk.Scrollbar(
            text_frame, orient="vertical", command=self.manual_values.yview
        )
        manual_scrollbar.grid(row=0, column=1, sticky="ns")
        self.manual_values.configure(yscrollcommand=manual_scrollbar.set)

    def _build_output_card(self, parent, row):
        card = self._card(parent, row)
        self._section_heading(card, "4. Choose where to save the summary")
        output_row = ttk.Frame(card, style="Card.TFrame")
        output_row.pack(fill="x")
        output_row.columnconfigure(0, weight=1)
        self.output_entry = ttk.Entry(output_row, textvariable=self.output_file)
        self.output_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.browse_output_button = ttk.Button(
            output_row, text="Save as...", command=self.browse_output
        )
        self.browse_output_button.grid(row=0, column=1)

    def _build_status_card(self, parent, row):
        card = self._card(parent, row, pady=(0, 0))
        self._section_heading(card, "Processing")
        self.progress_bar = ttk.Progressbar(
            card,
            variable=self.progress,
            maximum=100,
            mode="determinate",
        )
        self.progress_bar.pack(fill="x")
        self.status = ttk.Label(card, text="Ready. Choose an input CSV to get started.")
        self.status.pack(anchor="w", pady=(8, 2))
        self.row_status = ttk.Label(card, text="No rows processed.", style="Hint.TLabel")
        self.row_status.pack(anchor="w")

    def _set_listbox_message(self, message):
        self.value_listbox.config(state="normal")
        self.value_listbox.delete(0, tk.END)
        self.value_listbox.insert(tk.END, message)
        self.value_listbox.config(state="disabled")

    def browse_input(self):
        path = filedialog.askopenfilename(
            title="Select Input CSV",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not path:
            return

        try:
            with open(path, "r", encoding="utf-8-sig", newline="") as source:
                headers = next(csv.reader(source), None)
            if not headers:
                raise ValueError("The input CSV is empty or has no header row.")
            detect_required_columns(headers)
        except Exception as error:
            self.headers = []
            self.field_dropdown["values"] = []
            self.field_dropdown.set("")
            self.lookup_button.config(state="disabled")
            self._set_listbox_message("Select a valid CSV to begin.")
            messagebox.showerror("Input CSV Error", str(error))
            return

        self.headers = headers
        self.input_file.set(path)
        self.field_dropdown["values"] = [
            "{}  [Index: {}]".format(name, index)
            for index, name in enumerate(headers)
        ]
        self.field_dropdown.set("")
        self.lookup_button.config(state="disabled")
        self._set_listbox_message("Choose a filter field, then load its values.")
        self.manual_values.delete("1.0", tk.END)
        self.status.config(text="CSV loaded. Select a filter field.")
        self.row_status.config(text="Distinct-value lookup is optional.")
        self.progress.set(0)

        if not self.output_file.get():
            base = os.path.splitext(path)[0]
            self.output_file.set(base + "_taker_counts.csv")

    def on_filter_field_change(self, event=None):
        if self.loading_values or self.processing:
            return
        self._set_listbox_message(
            "Load distinct values, or enter filter values manually."
        )
        self.status.config(text="Filter field selected.")
        self.row_status.config(text="Lookup is optional; manual values work without it.")

    def load_filter_values(self):
        if self.loading_values or self.processing:
            return
        input_path = self.input_file.get()
        selected = self.field_dropdown.current()
        if not input_path or not os.path.isfile(input_path):
            messagebox.showerror("Input Required", "Please select a valid input CSV file.")
            return
        if selected < 0:
            messagebox.showwarning("Filter Field Required", "Please select a filter field.")
            return

        self.loading_values = True
        self.field_dropdown.config(state="disabled")
        self.lookup_button.config(state="disabled")
        self._set_listbox_message("Loading distinct values...")
        self.status.config(text="Scanning the selected CSV column...")
        self.row_status.config(text="This may take a moment for large dumps.")
        threading.Thread(
            target=self._filter_values_worker,
            args=(input_path, selected),
            daemon=True,
        ).start()

    def _filter_values_worker(self, input_path, filter_index):
        try:
            values = load_distinct_values(input_path, filter_index)
            self.events.put(("values_loaded", values))
        except Exception as error:
            self.events.put(("values_error", str(error)))

    def browse_output(self):
        path = filedialog.asksaveasfilename(
            title="Save CSV Summary",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
        )
        if path:
            self.output_file.set(path)

    def start_processing(self):
        if self.processing or self.loading_values:
            return

        input_path = self.input_file.get()
        output_path = self.output_file.get()
        selected = self.field_dropdown.current()
        if not input_path or not os.path.isfile(input_path):
            messagebox.showerror("Input Required", "Please select a valid input CSV file.")
            return
        if not output_path:
            messagebox.showerror("Output Required", "Please choose an output filename.")
            return
        if os.path.abspath(input_path) == os.path.abspath(output_path):
            messagebox.showerror(
                "Invalid Output",
                "Input and output files cannot be the same.",
            )
            return
        if selected < 0 or selected >= len(self.headers):
            messagebox.showerror("Filter Field Required", "Please select a filter field.")
            return

        manual_text = self.manual_values.get("1.0", "end-1c")
        manual_values = [line for line in manual_text.splitlines() if line != ""]
        selected_values = [
            self.value_listbox.get(index)
            for index in self.value_listbox.curselection()
        ]
        selected_values = list(dict.fromkeys(selected_values + manual_values))
        if not selected_values:
            messagebox.showerror(
                "Filter Values Required",
                "Select values from the lookup list or enter one or more values manually.",
            )
            return

        self.processing = True
        self.progress.set(0)
        self.status.config(text="Preparing the count...")
        self.row_status.config(text="Processed rows: 0")
        self.run_button.config(state="disabled", text="COUNTING...")
        self.field_dropdown.config(state="disabled")
        self.lookup_button.config(state="disabled")
        self.browse_input_button.config(state="disabled")
        self.browse_output_button.config(state="disabled")

        threading.Thread(
            target=self._processing_worker,
            args=(
                input_path,
                output_path,
                selected,
                selected_values,
                self.headers[selected],
            ),
            daemon=True,
        ).start()

    def _processing_worker(
        self, input_path, output_path, filter_index, filter_values, filter_header
    ):
        try:
            result = process_csv(
                input_path,
                output_path,
                filter_index,
                filter_values,
                filter_header,
                on_progress=lambda percentage, processed, matched: self.events.put(
                    ("progress", percentage, processed, matched)
                ),
                on_status=lambda text: self.events.put(("status", text)),
            )
            self.events.put(("complete", result))
        except Exception as error:
            self.events.put(("processing_error", str(error), output_path + ".processing.db"))

    def _finish_processing(self):
        self.processing = False
        self.run_button.config(state="normal", text="START COUNTING")
        self.field_dropdown.config(state="readonly")
        self.lookup_button.config(state="normal" if self.headers else "disabled")
        self.browse_input_button.config(state="normal")
        self.browse_output_button.config(state="normal")

    def _process_events(self):
        try:
            while True:
                event = self.events.get_nowait()
                event_type = event[0]

                if event_type == "progress":
                    _, percentage, processed, matched = event
                    self.progress.set(percentage)
                    self.status.config(text="Counting matching records...")
                    self.row_status.config(
                        text="Processed rows: {:,}  |  Matching rows: {:,}".format(
                            processed, matched
                        )
                    )
                elif event_type == "status":
                    self.status.config(text=event[1])
                elif event_type == "values_loaded":
                    values = event[1]
                    self.loading_values = False
                    self.field_dropdown.config(state="readonly")
                    self.lookup_button.config(state="normal")
                    self.value_listbox.config(state="normal")
                    self.value_listbox.delete(0, tk.END)
                    for value in values:
                        self.value_listbox.insert(tk.END, value)
                    if not values:
                        self.value_listbox.insert(tk.END, "No non-empty values found.")
                        self.value_listbox.config(state="disabled")
                    self.status.config(
                        text="Loaded {:,} distinct values.".format(len(values))
                    )
                    self.row_status.config(
                        text="Select one or more values, or add manual values."
                    )
                elif event_type == "values_error":
                    self.loading_values = False
                    self.field_dropdown.config(state="readonly")
                    self.lookup_button.config(state="normal")
                    self._set_listbox_message("Could not load values. Try another field.")
                    self.status.config(text="Distinct-value lookup failed.")
                    messagebox.showerror("Filter Values Error", event[1])
                elif event_type == "complete":
                    result = event[1]
                    self.progress.set(100)
                    self._finish_processing()
                    self.status.config(text="Counting completed successfully.")
                    self.row_status.config(
                        text="Processed rows: {:,}".format(result.processed_rows)
                    )
                    self._show_result(result)
                elif event_type == "processing_error":
                    _, error, db_path = event
                    self._finish_processing()
                    self.status.config(text="Counting failed.")
                    messagebox.showerror(
                        "Processing Error",
                        "{}\n\nThe temporary database, if created, was retained at:\n{}".format(
                            error, db_path
                        ),
                    )
        except queue.Empty:
            pass
        finally:
            self.root.after(100, self._process_events)

    @staticmethod
    def _show_result(result: ProcessingResult):
        messagebox.showinfo(
            "Summary ready",
            (
                "Processing completed successfully.\n\n"
                "Total rows: {:,}\n"
                "Matching rows: {:,}\n"
                "Unique taker records: {:,}\n"
                "Campaign + offer + filter combinations: {:,}\n\n"
                "Output:\n{}"
            ).format(
                result.processed_rows,
                result.matching_rows,
                result.unique_taker_records,
                result.combinations,
                result.output_path,
            ),
        )


def main():
    root = tk.Tk()
    TelecomDumpOfferWiseCounter(root)
    root.mainloop()


if __name__ == "__main__":
    main()
