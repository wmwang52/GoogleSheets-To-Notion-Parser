# Import necessary libraries for the script
import csv  # Module for reading and writing CSV files
import os  # Module for interacting with the operating system
import re  # Module for regular expressions
import tkinter as tk  # Module for creating graphical user interfaces
from tkinter import ttk, filedialog, messagebox  # Submodules from tkinter for various GUI components

import sv_ttk  # A theme for tkinter
from dotenv import load_dotenv  # Module for loading environment variables from a .env file
from notion_client import Client  # Module for interacting with the Notion API

# Initialize global variables to store the Notion database ID and file paths for properties and values CSVs
database_id = ""
propertiesFile = ""
valuesFile = ""


def format_path(input_path):
    """
    Formats the input file path to a relative path by extracting the filename.

    Args:
        input_path (str): The full path of the file.

    Returns:
        str: The relative path with the filename.
    """
    # Extract the filename from the full input path
    filename = os.path.basename(input_path)
    # Create the formatted relative path by prepending './' to the filename
    formatted_path = f"./{filename}"
    return formatted_path


def extract_database_id(url):
    """
    Extracts the database ID from a Notion URL.

    Args:
        url (str): The URL of the Notion database.

    Returns:
        str: The formatted database ID.

    Raises:
        ValueError: If the URL does not contain a valid database ID.
    """
    # Use regular expression to search for a 32-character hexadecimal string in the URL
    match = re.search(r"([0-9a-fA-F]{32})", url)
    if match:
        # Extract the matched raw ID string
        raw_id = match.group(1)
        # Format the raw ID into the standard Notion database ID format with hyphens
        return (
            f"{raw_id[:8]}-{raw_id[8:12]}-{raw_id[12:16]}-{raw_id[16:20]}-{raw_id[20:]}"
        )
    else:
        # Raise an error if no valid database ID is found in the URL
        raise ValueError("Invalid Notion URL")


def run(database_id):
    """
    Main function to read properties and values from environment files,
    load environment variables, and interact with the Notion API to create pages in the database.

    Args:
        database_id (str): The ID of the Notion database to populate.
    """

    def read_properties(properties_file):
        """
        Reads properties from the given properties file.

        Args:
            properties_file (str): The path to the properties file.

        Returns:
            dict: A dictionary with property names as keys and their types as values.
        """
        properties = {}
        with open(properties_file, "r") as file:
            for line in file:
                key, type_value = line.strip().split("%Type%: ")
                # Skip name-related fields as they will be handled separately
                if key in ["Name Field 1", "Name Field 2"]:
                    continue
                properties[key] = type_value
        # Ensure "Name" is a title type by combining name fields
        properties["Name"] = "title"
        return properties

    def read_values(values_file):
        """
        Reads values from the given values file.

        Args:
            values_file (str): The path to the values file.

        Returns:
            list: A list of values read from the file.
        """
        values = []
        with open(values_file, "r") as file:
            values = [line.strip() for line in file]
        return values

    # Read properties and values from the specified .env files
    properties = read_properties(propertiesFile)
    values = read_values(valuesFile)

    # Load environment variables from a .env file
    load_dotenv()

    # Access the NOTION_TOKEN environment variable
    notion_token = os.getenv("NOTION_TOKEN")

    # Check if the NOTION_TOKEN is available in the environment variables
    if notion_token is None:
        # If the token is not found, raise an error
        raise ValueError("No NOTION_TOKEN found in environment variables")

    # Initialize the Notion client using the retrieved token
    notion = Client(auth=notion_token)

    def create_callout_block(question, answer):
        """
        Creates a callout block for a question and an answer, handling URLs in the answer text.

        Args:
            question (str): The question text.
            answer (str): The answer text, which may contain URLs.

        Returns:
            list: A list of blocks representing the callout and associated content.
        """
        url_pattern = re.compile(r'(http[s]?://\S+)')
        answer_blocks = []
        last_pos = 0

        for match in url_pattern.finditer(answer):
            url = match.group(0)
            start, end = match.span()

            if start > last_pos:
                answer_blocks.append({
                    "type": "text",
                    "text": {
                        "content": answer[last_pos:start]
                    }
                })

            answer_blocks.append({
                "type": "text",
                "text": {
                    "content": url,
                    "link": {
                        "url": url
                    }
                },
                "annotations": {
                    "underline": True,
                    "color": "blue"
                }
            })

            last_pos = end

        if last_pos < len(answer):
            answer_blocks.append({
                "type": "text",
                "text": {
                    "content": answer[last_pos:]
                }
            })

        return [
            {
                "object": "block",
                "type": "callout",
                "callout": {
                    "icon": {"type": "emoji", "emoji": "💬"},  # Emoji for the question
                    "rich_text": [
                        {
                            "type": "text",
                            "text": {"content": question},  # Content of the question
                            "annotations": {
                                "bold": True  # Make the question text bold
                            },
                        }
                    ],
                },
            },
            {
                "object": "block",
                "type": "quote",
                "quote": {
                    "rich_text": answer_blocks
                },
            },
            {
                "object": "block",
                "type": "callout",
                "callout": {
                    "icon": {
                        "type": "emoji",
                        "emoji": "💡",  # Emoji for the interviewer comment
                    },
                    "color": "green_background",
                    "rich_text": [
                        {
                            "type": "text",
                            "text": {
                                "content": "Interviewer Comment:",
                            },
                            "annotations": {
                                "bold": True  # Make the interviewer comment text bold
                            },
                        }
                    ],
                },
            },
            {
                "object": "block",
                "type": "divider",
                "divider": {},  # Divider to separate sections
            },
        ]

    def create_page(database_id, row, other_fields):
        """
        Creates a page in the specified Notion database using the data from a CSV row.

        Args:
            database_id (str): The ID of the Notion database.
            row (dict): A dictionary containing data from a row of the CSV file.
            other_fields (dict): A dictionary containing additional fields to be added to the Notion page.

        Returns:
            dict: The created Notion page.
        """
        children_blocks = []  # List to hold the content blocks for the Notion page

        # List of questions and answers to be added to the Notion page
        questions_answers = [
            {"question": key, "answer": other_fields.get(key, "")} for key in values
        ]

        # Create callout blocks for each question and answer and add them to the children_blocks list
        for qa in questions_answers:
            children_blocks.extend(create_callout_block(qa["question"], qa["answer"]))

        # Create the Notion page with the provided properties and content blocks
        # Update these field names to match your actual CSV structure
        name_field_1 = row.get('Name Field 1', '')  # Replace with your actual field name
        name_field_2 = row.get('Name Field 2', '')  # Replace with your actual field name
        
        page_properties = {
            "Name": {
                "title": [
                    {
                        "type": "text",
                        "text": {"content": f"{name_field_1} {name_field_2}"},
                    }
                ]
            }
        }

        # Add the properties defined in properties.env to page_properties
        for prop, type_value in properties.items():
            if type_value == "rich_text":
                print(row.get(prop, ""))
                page_properties[prop] = {
                    "rich_text": [
                        {"type": "text", "text": {"content": row.get(prop, "")}}
                    ]
                }
            elif type_value == "select":
                option = row.get(prop, "")
                if option:
                    page_properties[prop] = {"select": {"name": option}}
            elif type_value == "multi_select":
                options = row.get(prop, "").split(",")
                if options:
                    page_properties[prop] = {
                        "multi_select": [{"name": val.strip()} for val in options]
                    }

        # Create and return the page in the Notion database
        page = notion.pages.create(
            parent={"database_id": database_id},
            properties=page_properties,
            children=children_blocks,
        )
        return page

    def map_year(year_str):
        """
        Maps a year string to a corresponding select option.

        Args:
            year_str (str): The year string to map.

        Returns:
            str: The mapped select option.
        """
        # Update this mapping to match your actual data structure
        mapping = {
            "Year 1": "Year 1",
            "Year 2": "Year 2", 
            "Year 3": "Year 3",
            "Year 4": "Year 4",
        }
        return mapping.get(year_str, "Other")  # Default to "Other" if not found

    def map_semesters(sem_str):
        """
        Maps a semester string to a corresponding select option.

        Args:
            sem_str (str): The semester string to map.

        Returns:
            str: The mapped select option.
        """
        # Update this mapping to match your actual data structure
        mapping = {
            "0": "0",
            "1": "1",
            "2": "2",
            "3": "3",
            "4": "4",
            "5": "5",
            "6": "6",
            "7": "7",
            "8": "8",
        }
        return mapping.get(
            sem_str.split()[0], "Other"
        )  # Extract the first number and map it

    def populate_database_from_csv(file_path, database_id):
        """
        Reads data from a CSV file and populates the Notion database.

        Args:
            file_path (str): The path to the CSV file.
            database_id (str): The ID of the Notion database to populate.
        """
        with open(file_path, newline="") as csvfile:
            reader = csv.DictReader(
                csvfile, delimiter="\t"
            )  # Read the CSV file using tab as the delimiter
            headers = reader.fieldnames
            print("CSV Headers:", headers)  # Print headers for debugging
            for row in reader:
                other_fields = {key: row[key] for key in values}
                # Create a new page in the Notion database using the extracted data
                create_page(database_id, row, other_fields)

    # Path to the CSV file to be read
    csv_file_path = "./output_table.txt"
    # Populate the database using the CSV file
    populate_database_from_csv(csv_file_path, database_id)

    # Print a message indicating successful population of the database
    print("Database populated with data from CSV file successfully.")


def load_file(var):
    """
    Opens a file dialog to select an .env file and sets the selected file path to the given variable.

    Args:
        var (tk.StringVar): The Tkinter variable to set with the selected file path.
    """
    # Open a file dialog starting at the current working directory, filtering for .env files
    file_path = filedialog.askopenfilename(
        initialdir=os.getcwd(), filetypes=[("ENV files", "*.env")]
    )
    # If a file is selected, set the variable with the file path
    if file_path:
        var.set(file_path)


def save_changes(properties, values, properties_file, values_file):
    """
    Saves properties and values to their respective files.

    Args:
        properties (dict): A dictionary of properties to be saved.
        values (list): A list of values to be saved.
        properties_file (str): The path to the properties file.
        values_file (str): The path to the values file.
    """
    # Write properties to the properties file
    with open(properties_file, "w") as file:
        for prop, type_value in properties.items():
            file.write(f"{prop}%Type%: {type_value}\n")

    # Write values to the values file
    with open(values_file, "w") as file:
        for value in values:
            file.write(f"{value}\n")


def on_submit_url():
    """
    Extracts the database ID from the Notion URL, updates the global variable,
    and transitions to the properties frame if the URL is valid.
    """
    # Get the URL from the Tkinter variable
    notion_url = url_var.get()
    try:
        # Extract the database ID from the URL and update the global variable
        global database_id
        database_id = extract_database_id(notion_url)

        # Hide the URL entry frame and show the properties frame
        url_frame.pack_forget()
        properties_frame.pack(fill="both", expand=True, padx=10, pady=10)
    except ValueError as e:
        # Show an error message if the URL is invalid
        messagebox.showerror("Error", str(e))


def on_submit():
    """
    Handler for the submit button. Reads file paths for properties and values,
    processes them, and opens an edit window if both files are selected.
    """
    global propertiesFile
    global valuesFile

    # Format the file paths to relative paths and update the global variables
    propertiesFile = format_path(properties_var.get())
    valuesFile = format_path(values_var.get())

    # Debugging prints to check the file paths
    print(properties_var.get())
    print(values_var.get())

    # Get the file paths from the Tkinter variables
    properties_file = properties_var.get()
    values_file = values_var.get()

    # Check if both file paths are provided
    if properties_file and values_file:
        # Read properties and values from the provided files
        properties = read_properties(properties_file)
        values = read_values(values_file)

        # Open the edit window with the read properties and values
        open_edit_window(properties, values, properties_file, values_file)
    else:
        # Show an error message if either file path is missing
        messagebox.showerror("Error", "Please select both properties and values files.")


def read_properties(properties_file):
    """
    Reads properties from the given properties file.

    Args:
        properties_file (str): The path to the properties file.

    Returns:
        dict: A dictionary with property names as keys and their types as values.
    """
    properties = {}
    with open(properties_file, "r") as file:
        for line in file:
            key, type_value = line.strip().split("%Type%: ")
            properties[key] = type_value
    return properties


def read_values(values_file):
    """
    Reads values from the given values file.

    Args:
        values_file (str): The path to the values file.

    Returns:
        list: A list of values read from the file.
    """
    values = []
    with open(values_file, "r") as file:
        values = [line.strip() for line in file]
    return values


def open_edit_window(properties, values, properties_file, values_file):
    """
    Opens an edit window for modifying properties and values.

    Args:
        properties (dict): A dictionary of properties to edit.
        values (list): A list of values to edit.
        properties_file (str): The path to the properties file.
        values_file (str): The path to the values file.
    """
    # Create a new top-level window
    edit_window = tk.Toplevel(root)
    edit_window.title("Edit Properties and Values")
    edit_window.geometry("1600x900")  # Set a larger window size

    # Create frames for properties and values
    prop_frame = ttk.LabelFrame(edit_window, text="Properties")
    prop_frame.pack(side="top", fill="both", expand=True, padx=10, pady=10)
    val_frame = ttk.LabelFrame(edit_window, text="Values")
    val_frame.pack(side="top", fill="both", expand=True, padx=10, pady=10)

    # Create scrollable frames for properties
    prop_canvas = tk.Canvas(prop_frame)
    prop_scrollbar = ttk.Scrollbar(
        prop_frame, orient="vertical", command=prop_canvas.yview
    )
    prop_scrollable_frame = ttk.Frame(prop_canvas)

    prop_scrollable_frame.bind(
        "<Configure>",
        lambda e: prop_canvas.configure(scrollregion=prop_canvas.bbox("all")),
    )

    prop_canvas.create_window((0, 0), window=prop_scrollable_frame, anchor="nw")
    prop_canvas.configure(yscrollcommand=prop_scrollbar.set)

    # Create scrollable frames for values
    val_canvas = tk.Canvas(val_frame)
    val_scrollbar = ttk.Scrollbar(
        val_frame, orient="vertical", command=val_canvas.yview
    )
    val_scrollable_frame = ttk.Frame(val_canvas)

    val_scrollable_frame.bind(
        "<Configure>",
        lambda e: val_canvas.configure(scrollregion=val_canvas.bbox("all")),
    )

    val_canvas.create_window((0, 0), window=val_scrollable_frame, anchor="nw")
    val_canvas.configure(yscrollcommand=val_scrollbar.set)

    # Pack the canvases and scrollbars
    prop_canvas.pack(side="left", fill="both", expand=True)
    prop_scrollbar.pack(side="right", fill="y")
    val_canvas.pack(side="left", fill="both", expand=True)
    val_scrollbar.pack(side="right", fill="y")

    # Lists to keep track of property and value entry widgets
    prop_entries = []
    val_entries = []

    def delete_property(entry, prop_var, type_var):
        """
        Deletes a property entry from the UI and the internal list.

        Args:
            entry (ttk.Frame): The frame containing the property entry.
            prop_var (tk.StringVar): The variable holding the property name.
            type_var (tk.StringVar): The variable holding the property type.
        """
        entry.destroy()
        prop_entries.remove((prop_var, type_var))

    def delete_value(entry, var):
        """
        Deletes a value entry from the UI and the internal list.

        Args:
            entry (ttk.Frame): The frame containing the value entry.
            var (tk.StringVar): The variable holding the value.
        """
        entry.destroy()
        val_entries.remove(var)

    col_count = 2  # Number of columns for properties and values

    # Load properties into a grid
    for i, (prop, type_value) in enumerate(properties.items()):
        prop_var = tk.StringVar(value=prop)
        type_var = tk.StringVar(value=type_value)
        frame = ttk.Frame(prop_scrollable_frame)
        frame.grid(row=i // col_count, column=(i % col_count) * 2, padx=5, pady=2)
        ttk.Entry(frame, textvariable=prop_var, width=30).pack(
            side="left", padx=5, pady=2
        )
        ttk.Entry(frame, textvariable=type_var, width=20).pack(
            side="left", padx=5, pady=2
        )
        ttk.Button(
            frame,
            text="Delete",
            command=lambda e=frame, p=prop_var, t=type_var: delete_property(e, p, t),
        ).pack(side="left", padx=5, pady=2)
        prop_entries.append((prop_var, type_var))

    # Load values into a grid
    for i, value in enumerate(values):
        value_var = tk.StringVar(value=value)
        frame = ttk.Frame(val_scrollable_frame)
        frame.grid(row=i // col_count, column=(i % col_count) * 2, padx=5, pady=2)
        ttk.Entry(frame, textvariable=value_var, width=50).pack(
            side="left", padx=5, pady=2
        )
        ttk.Button(
            frame,
            text="Delete",
            command=lambda e=frame, v=value_var: delete_value(e, v),
        ).pack(side="left", padx=5, pady=2)
        val_entries.append(value_var)

    def on_save():
        """
        Handler for the save button. Saves the modified properties and values to their respective files.
        """
        new_properties = {
            prop_var.get(): type_var.get() for prop_var, type_var in prop_entries
        }
        new_values = [value_var.get() for value_var in val_entries]
        save_changes(new_properties, new_values, properties_file, values_file)
        messagebox.showinfo("Success", "Changes saved successfully!")

    def on_submit_edit():
        """
        Handler for the submit button. Saves the modified properties and values,
        closes the edit window, and runs the main program with the updated data.
        """
        new_properties = {
            prop_var.get(): type_var.get() for prop_var, type_var in prop_entries
        }
        new_values = [value_var.get() for value_var in val_entries]
        save_changes(new_properties, new_values, properties_file, values_file)
        edit_window.destroy()
        run(
            database_id
        )  # Here you can call the next function or proceed with the next part of your program

    # Create and pack the buttons for saving and submitting
    button_frame = ttk.Frame(edit_window)
    button_frame.pack(fill="x", padx=10, pady=10)
    ttk.Button(button_frame, text="Save Changes", command=on_save).pack(
        side="left", padx=5, pady=5
    )
    ttk.Button(button_frame, text="Submit", command=on_submit_edit).pack(
        side="left", padx=5, pady=5
    )


# Initialize the main window
root = tk.Tk()
root.title("Notion Integration")  # Set the title of the main window

# Set up the Sun Valley theme
sv_ttk.set_theme("dark")  # Apply the dark theme from the Sun Valley ttk theme library

# Variables to hold the selected file paths
url_var = tk.StringVar()  # Variable to hold the Notion URL
properties_var = tk.StringVar()  # Variable to hold the path to the properties file
values_var = tk.StringVar()  # Variable to hold the path to the values file

# Frame for URL input
url_frame = ttk.Frame(root)  # Create a frame for the URL input
url_frame.pack(fill="both", expand=True, padx=10, pady=10)  # Pack the frame with padding

# URL input
ttk.Label(url_frame, text="Notion URL:").pack(side="left", padx=5, pady=5)  # Label for the URL input
ttk.Entry(url_frame, textvariable=url_var, width=50).pack(side="left", padx=5, pady=5)  # Entry field for the URL
ttk.Button(url_frame, text="Submit", command=on_submit_url).pack(side="left", padx=5,
                                                                 pady=5)  # Submit button for the URL

# Frame for file selection
properties_frame = ttk.Frame(root)  # Create a frame for file selection

# File selection for properties file
prop_frame = ttk.Frame(properties_frame)  # Create a sub-frame for the properties file selection
prop_frame.pack(fill="x", padx=5, pady=5)  # Pack the sub-frame with padding
ttk.Label(prop_frame, text="Properties File:").pack(side="left", padx=5, pady=5)  # Label for the properties file
ttk.Entry(prop_frame, textvariable=properties_var, width=50).pack(side="left", padx=5,
                                                                  pady=5)  # Entry field for the properties file path
ttk.Button(prop_frame, text="Browse", command=lambda: load_file(properties_var)).pack(side="left", padx=5,
                                                                                      pady=5)  # Browse button for selecting the properties file

# File selection for values file
val_frame = ttk.Frame(properties_frame)  # Create a sub-frame for the values file selection
val_frame.pack(fill="x", padx=5, pady=5)  # Pack the sub-frame with padding
ttk.Label(val_frame, text="Values File:").pack(side="left", padx=5, pady=5)  # Label for the values file
ttk.Entry(val_frame, textvariable=values_var, width=50).pack(side="left", padx=5,
                                                             pady=5)  # Entry field for the values file path
ttk.Button(val_frame, text="Browse", command=lambda: load_file(values_var)).pack(side="left", padx=5,
                                                                                 pady=5)  # Browse button for selecting the values file

# Submit button
ttk.Button(properties_frame, text="Submit", command=on_submit).pack(side="top", padx=5,
                                                                    pady=5)  # Submit button for the properties and values files

# Start the Tkinter main loop
root.mainloop()  # Run the main loop of the Tkinter application
