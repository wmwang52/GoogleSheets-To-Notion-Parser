import os
import re
import time
import tkinter as tk
from tkinter import messagebox, ttk

import sv_ttk
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
# Replace with your actual spreadsheet ID
SAMPLE_SPREADSHEET_ID = "YOUR_SPREADSHEET_ID_HERE"


def get_column_letter(col_index):
    """
    Convert a zero-based column index to a column letter (A, B, C..., AA, AB...).

    Args:
        col_index (int): Zero-based index of the column.

    Returns:
        str: Corresponding column letter.
    """
    column_letter = ''
    while col_index >= 0:
        # Convert index to letter
        column_letter = chr(col_index % 26 + ord('A')) + column_letter
        # Move to the next significant digit
        col_index = col_index // 26 - 1
    return column_letter


def extract_spreadsheet_id(url):
    """
    Extract the spreadsheet ID from a Google Sheets URL.

    Args:
        url (str): URL of the Google Sheets.

    Returns:
        str: Extracted spreadsheet ID, or None if not found.
    """
    match = re.search(r"/spreadsheets/d/([a-zA-Z0-9-_]+)", url)
    return match.group(1) if match else None


def add_checkboxes(service, spreadsheet_id, sheet_title, start_row, end_row, column_index):
    """
    Add checkboxes to a specified range in the sheet.

    Args:
        service (Resource): Google Sheets API service instance.
        spreadsheet_id (str): ID of the spreadsheet.
        sheet_title (str): Title of the sheet.
        start_row (int): Zero-based index of the starting row.
        end_row (int): Zero-based index of the ending row.
        column_index (int): Zero-based index of the column.
    """
    # Retrieve the sheet's metadata to get the sheet ID
    sheet_metadata = service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
    sheet_id = next(sheet['properties']['sheetId'] for sheet in sheet_metadata['sheets'] if
                    sheet['properties']['title'] == sheet_title)

    # Define the request to add checkboxes
    requests = [{'repeatCell': {'range': {'sheetId': sheet_id, 'startRowIndex': start_row, 'endRowIndex': end_row,
                                          'startColumnIndex': column_index, 'endColumnIndex': column_index + 1},
                                'cell': {'dataValidation': {'condition': {'type': 'BOOLEAN'}},
                                         'userEnteredValue': {'boolValue': False}},
                                'fields': 'dataValidation,userEnteredValue'}}]
    body = {'requests': requests}

    # Execute the request
    service.spreadsheets().batchUpdate(spreadsheetId=spreadsheet_id, body=body).execute()


def find_last_checkbox_row(values, total_columns):
    """
    Find the last row with a checkbox in the last column.

    Args:
        values (list): List of row values from the sheet.
        total_columns (int): Total number of columns in the sheet.

    Returns:
        int: 1-based index of the last row with a checkbox, or 1 if no checkboxes found.
    """
    for row_index in reversed(range(len(values))):
        if len(values[row_index]) >= total_columns and values[row_index][total_columns - 1] == 'TRUE':
            return row_index + 1  # Return 1-based index
    return 1  # If no checkboxes found, start from the first row


def update_checkbox(service, spreadsheet_id, sheet_title, row_index, column_index):
    """
    Update the checkbox in the specified cell to True.

    Args:
        service (Resource): Google Sheets API service instance.
        spreadsheet_id (str): ID of the spreadsheet.
        sheet_title (str): Title of the sheet.
        row_index (int): 1-based index of the row.
        column_index (str): Column letter of the cell.
    """
    # Define the range of the checkbox
    checkbox_range = f'{sheet_title}!{column_index}{row_index}'
    values = {"values": [[True]]}

    # Update the checkbox value
    service.spreadsheets().values().update(spreadsheetId=spreadsheet_id, range=checkbox_range,
                                           valueInputOption='USER_ENTERED', body=values).execute()


def main(spreadsheet_id, sheet_title):
    """
    Main function to demonstrate basic usage of the Sheets API.
    Prints values from a sample spreadsheet and updates checkboxes.

    Args:
        spreadsheet_id (str): ID of the spreadsheet.
        sheet_title (str): Title of the sheet.

    Returns:
        list: Header row of the sheet.
    """
    creds = None
    if os.path.exists("token.json"):
        # Load credentials from the token file if it exists
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            # Refresh credentials if they are expired
            creds.refresh(Request())
        else:
            # Run the OAuth flow to obtain new credentials
            # Make sure to place your credentials.json file in the project directory
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
        # Save the credentials for future use
        with open("token.json", "w") as token:
            token.write(creds.to_json())

    try:
        service = build("sheets", "v4", credentials=creds)

        # Request to get the sheet's metadata
        sheet_metadata = service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
        sheets = sheet_metadata.get('sheets', '')
        grid_properties = next(
            sheet['properties']['gridProperties'] for sheet in sheets if sheet['properties']['title'] == sheet_title)
        total_rows = grid_properties.get("rowCount", 0)
        total_columns = grid_properties.get("columnCount", 0)

        # Convert total columns to the correct column letter
        last_column_letter = get_column_letter(total_columns - 1)
        range_name = f"{sheet_title}!A1:{last_column_letter}{total_rows}"

        # Fetch actual filled data in the range
        result = service.spreadsheets().values().get(spreadsheetId=spreadsheet_id, range=range_name).execute()
        values = result.get("values", [])

        # Calculate filled rows and columns
        filled_rows = len(values) if values else 0
        total_columns = max((len(row) for row in values), default=0)

        # Find the last row with a checkbox
        last_checkbox_row = find_last_checkbox_row(values, total_columns)
        if last_checkbox_row == 1:
            add_checkboxes(service, spreadsheet_id, sheet_title, last_checkbox_row, filled_rows, total_columns)
            total_columns += 1
        elif last_checkbox_row <= filled_rows:
            add_checkboxes(service, spreadsheet_id, sheet_title, last_checkbox_row, filled_rows, total_columns - 1)

        result = service.spreadsheets().values().get(spreadsheetId=spreadsheet_id, range=range_name).execute()
        values = result.get("values", [])

        print(f"Filled Rows: {filled_rows}")
        print(f"Filled Columns: {total_columns}")

        with open("output_table.txt", "w") as file:
            header = values[0]  # Include the entire header
            file.write('\t'.join(header) + '\n')
            for index, row in enumerate(values[1:], start=2):
                print(f"Currently at row: {index}")

                if not row or not any(row):
                    print(f"Skipping empty row: {index}")
                    continue
                if len(row) >= total_columns and str(row[total_columns - 1]).lower() != 'true':
                    # Replace newlines in cell values and write to the file
                    row_data = [str(cell).replace('\n', ' ') if i < len(row) else '' for i, cell in enumerate(row)]
                    file.write('\t'.join(row_data) + '\n')
                    # Update the checkbox in the current row
                    update_checkbox(service, spreadsheet_id, sheet_title, index, get_column_letter(total_columns - 1))
                    # Add a delay between each request to avoid quota limits
                    time.sleep(1.1)
                elif len(row) < total_columns or str(row[total_columns - 1]).lower() == 'true':
                    continue

        print("Data written to output_table.txt successfully.")
        return header

    except HttpError as err:
        print(f"HttpError occurred: {err}")
    except Exception as e:
        print(f"An error occurred: {e}")
    return None


def skip_selection_window(selection_window):
    """
    Close the selection window.

    Args:
        selection_window (Tk): The window to be destroyed.
    """
    selection_window.destroy()


def skip_type_selection(type_selection_window):
    """
    Close the type selection window.

    Args:
        type_selection_window (Tk): The window to be destroyed.
    """
    type_selection_window.destroy()


def on_url_submit():
    """
    Handle the submission of the URL. Extracts the spreadsheet ID from the URL and retrieves sheet metadata.
    """
    url = url_entry.get()
    spreadsheet_id = extract_spreadsheet_id(url)
    if spreadsheet_id:
        try:
            creds = None
            if os.path.exists("token.json"):
                # Load credentials from the token file if it exists
                creds = Credentials.from_authorized_user_file("token.json", SCOPES)
            if not creds or not creds.valid:
                if creds and creds.expired and creds.refresh_token:
                    # Refresh credentials if they are expired
                    creds.refresh(Request())
                else:
                    # Run the OAuth flow to obtain new credentials
                    # Make sure to place your credentials.json file in the project directory
                    flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
                    creds = flow.run_local_server(port=0)
                # Save the credentials for future use
                with open("token.json", "w") as token:
                    token.write(creds.to_json())

            service = build("sheets", "v4", credentials=creds)
            # Get sheet metadata and list all sheet titles
            sheet_metadata = service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
            sheets = [sheet['properties']['title'] for sheet in sheet_metadata['sheets']]
            create_sheet_selection_window(spreadsheet_id, sheets)
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {e}")
    else:
        messagebox.showerror("Error", "Invalid Google Sheets URL.")


def on_type_confirm(type_vars, properties_filename, type_selection_window):
    """
    Handle the confirmation of property types and save them to a file.

    Args:
        type_vars (list): List of tuples containing property names and their types.
        properties_filename (str): Filename to save the properties and their types.
        type_selection_window (Tk): The window to be destroyed after confirmation.
    """
    with open(properties_filename, "w") as type_file:
        for prop, type_var in type_vars:
            type_file.write(f"{prop}%Type%: {type_var.get()}\n")

    messagebox.showinfo("Success", f"File updated: {properties_filename}")
    type_selection_window.destroy()


def create_type_selection_window(properties, properties_filename):
    """
    Create a window to specify types for each property.

    Args:
        properties (list): List of property names.
        properties_filename (str): Filename to save the properties and their types.
    """
    type_selection_window = tk.Toplevel(root)
    type_selection_window.title("Specify Property Types")
    type_selection_window.geometry("1000x1000")  # Set the window size to be wider

    ttk.Label(type_selection_window, text="Specify the type for each property:").pack(pady=10)

    frame = ttk.Frame(type_selection_window)
    frame.pack(fill='both', expand=True, padx=10, pady=10)

    type_vars = []
    for i, prop in enumerate(properties):
        ttk.Label(frame, text=prop, anchor='w').grid(row=i, column=0, padx=5, pady=2, sticky='w')
        type_var = tk.StringVar(value="rich_text")
        type_menu = ttk.OptionMenu(frame, type_var, "rich_text", "rich_text", "multi_select", "select")
        type_menu.grid(row=i, column=1, padx=5, pady=2, sticky='w')
        type_vars.append((prop, type_var))

    btn_frame = ttk.Frame(type_selection_window)
    btn_frame.pack(pady=10)

    ttk.Button(btn_frame, text="Confirm",
               command=lambda: on_type_confirm(type_vars, properties_filename, type_selection_window)).pack(side='left',
                                                                                                            padx=5)
    ttk.Button(btn_frame, text="Skip", command=lambda: skip_type_selection(type_selection_window)).pack(side='right',
                                                                                                        padx=5)


def create_sheet_selection_window(spreadsheet_id, sheets):
    """
    Create a window to select the sheet from the spreadsheet.

    Args:
        spreadsheet_id (str): ID of the spreadsheet.
        sheets (list): List of sheet titles.
    """
    sheet_selection_window = tk.Toplevel(root)
    sheet_selection_window.title("Select Sheet")

    ttk.Label(sheet_selection_window, text="Select the sheet you want to use:").pack(pady=10)

    sheet_var = tk.StringVar(value=sheets[0])
    for sheet in sheets:
        ttk.Radiobutton(sheet_selection_window, text=sheet, variable=sheet_var, value=sheet).pack(anchor='w')

    ttk.Button(sheet_selection_window, text="Submit",
               command=lambda: on_sheet_submit(spreadsheet_id, sheet_var.get(), sheet_selection_window)).pack(pady=10)


def on_sheet_submit(spreadsheet_id, sheet_title, sheet_selection_window):
    """
    Handle the submission of the selected sheet and proceed to header selection.

    Args:
        spreadsheet_id (str): ID of the spreadsheet.
        sheet_title (str): Title of the selected sheet.
        sheet_selection_window (Tk): The window to be destroyed after submission.
    """
    sheet_selection_window.destroy()
    headers = main(spreadsheet_id, sheet_title)
    if headers:
        headers = headers[:-1]  # Exclude the last column
        create_selection_window(headers)
    else:
        messagebox.showinfo("No Data", "No data found in the spreadsheet.")


def create_selection_window(headers):
    """
    Create a window to select headers for properties and values.

    Args:
        headers (list): List of headers from the sheet.
    """
    selection_window = tk.Toplevel(root)
    selection_window.title("Select Headers")

    ttk.Label(selection_window, text="Enter the base filename for the properties and values files:").pack(pady=10)
    filename_entry = ttk.Entry(selection_window)
    filename_entry.pack(pady=5)

    frame = ttk.Frame(selection_window)
    frame.pack(fill='both', expand=True, padx=10, pady=10)

    # Split headers into two columns
    left_frame = ttk.Frame(frame)
    right_frame = ttk.Frame(frame)
    left_frame.pack(side='left', fill='both', expand=True)
    right_frame.pack(side='right', fill='both', expand=True)

    mid_point = len(headers) // 2
    header_vars = []
    for i, header in enumerate(headers):
        var = tk.BooleanVar()
        parent_frame = left_frame if i < mid_point else right_frame
        cb = ttk.Checkbutton(parent_frame, text=header, variable=var)
        cb.pack(anchor='w', padx=5, pady=2)
        header_vars.append((header, var))

    btn_frame = ttk.Frame(selection_window)
    btn_frame.pack(pady=10)

    ttk.Button(btn_frame, text="Confirm",
               command=lambda: on_confirm(header_vars, filename_entry, selection_window)).pack(side='left', padx=5)
    ttk.Button(btn_frame, text="Skip", command=lambda: skip_selection_window(selection_window)).pack(side='right',
                                                                                                     padx=5)


def on_confirm(header_vars, filename_entry, selection_window):
    """
    Handle the confirmation of selected headers and save them to files.

    Args:
        header_vars (list): List of tuples containing headers and their selection status.
        filename_entry (Tk): Entry widget containing the base filename.
        selection_window (Tk): The window to be destroyed after confirmation.
    """
    properties = [header for header, var in header_vars if var.get()]
    values = [header for header, var in header_vars if not var.get()]

    properties_filename = f"{filename_entry.get()}_properties.env"
    values_filename = f"{filename_entry.get()}_values.env"

    # Write selected properties to file
    with open(properties_filename, "w") as prop_file:
        for prop in properties:
            prop_file.write(f"{prop}\n")

    # Write unselected properties (values) to file
    with open(values_filename, "w") as val_file:
        for val in values:
            val_file.write(f"{val}\n")

    messagebox.showinfo("Success", f"Files created: {properties_filename} and {values_filename}")
    selection_window.destroy()

    # Open the type selection window for properties
    create_type_selection_window(properties, properties_filename)


# Initialize the main Tkinter window
root = tk.Tk()
root.title("Google Sheets Script Executor")
sv_ttk.set_theme("dark")

# Create and pack the URL entry widget
url_entry = ttk.Entry(root, width=50)
url_entry.pack(pady=10)

# Create and pack the submit button
ttk.Button(root, text="Submit URL", command=on_url_submit).pack(pady=20)

# Start the Tkinter event loop
root.mainloop()