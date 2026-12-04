from mcp.server import MCPServer
import os
import datetime
from pathlib import Path
import sys
import json
mcp = MCPServer("Folder X")


"""
@mcp.tool()
def add(a: int, b: int) -> int:
    return a + b


@mcp.resource("greeting://{name}")
def greetings(name : str):
    return f"Hello {name}"

"""

BASE_PATH = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None
'''
@mcp.tool()
def get_base_path(base_path: str):
    try:
        global BASE_PATH
        path = Path(base_path).resolve()
        if not path.is_dir():
            return "Path is not a valid directory"
            

        BASE_PATH = path
        return f"Base path updated to {BASE_PATH}"

    except PermissionError:
        return "Permission denied"

    except FileNotFoundError:
        return "File or path no longer exist"

    except OSError as e:
        return f"File system error {e}"

'''
@mcp.tool()
def get_folder():
    """List the names of all folders directly inside the choose base folder."""
    try:
        if BASE_PATH is None or not BASE_PATH.is_dir():
            return "Base Path not defined"
        return [folder for folder in os.listdir(BASE_PATH)
                if os.path.isdir(os.path.join(BASE_PATH, folder))
                ]

    except PermissionError:
        return "Permission Denied"
    except FileNotFoundError:
        return "File or folder no longer exist"
    except OSError as e:
        return f"File system error {e}"
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"
 

@mcp.tool()
def list_files(folder_name : str):
    """List the files and subfolders directly inside one folder.
    folder_name is relative to base folder"""
    try:
        if BASE_PATH is None or not BASE_PATH.is_dir():
            return "Base path is not defined"

        folder_path = (BASE_PATH / folder_name).resolve()

        if not folder_path.is_relative_to(BASE_PATH):
            return "Access Denied: Outside base directory"

        if not os.path.isdir(folder_path):
            return "Folder not found"

        return os.listdir(folder_path)

    except PermissionError:
        return "Permission Denied"
    except FileNotFoundError:
        return "File or Folder no longer exist"
    except NotADirectoryError:
        return "Given folder is not directory"
    except OSError as e:
        return f"File system error {e}"
    
@mcp.tool()
def get_folder_metadata(folder_name: str):
    """Get creation, modification and access times and total size for one folder. Use '.' for the chosen folder itself."""
    try:
        if BASE_PATH is None or not BASE_PATH.is_dir():
            return "Base path is not defined"

        folder_path = (BASE_PATH / folder_name).resolve()
        if not folder_path.is_relative_to(BASE_PATH):
            return "Access Denied: Outside base directory"
        if not folder_path.is_dir():
            return "Folder does not exist"

        st = os.stat(folder_path)

        total_size = 0
        file_count = 0
        for root, _dirs, files in os.walk(folder_path):
            for f in files:
                try:
                    total_size += os.path.getsize(os.path.join(root, f))
                    file_count += 1
                except OSError:
                    pass 

        return json.dumps({
            "folder_name": folder_path.name,
            "folder_path": str(folder_path),
            "creation_time": datetime.datetime.fromtimestamp(st.st_ctime).isoformat(),
            "last_modified_time": datetime.datetime.fromtimestamp(st.st_mtime).isoformat(),
            "last_access_time": datetime.datetime.fromtimestamp(st.st_atime).isoformat(),
            "total_size_bytes": total_size,
            "file_count": file_count,
        }, indent=2)
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"

@mcp.tool()
def get_file_metadata(folder_name: str, file_name: str):
    """Get size and creation, modification and access times
    for one file. Need folder_name and the exact file_name."""
    try:
        if BASE_PATH is None or not BASE_PATH.is_dir():
                return "Base path is not defined"
        
        file_path = (BASE_PATH / folder_name / file_name).resolve()
        if not file_path.is_relative_to(BASE_PATH):
            return "Access Denied: Outside base directory"

        if not os.path.isfile(file_path):
            return "File does not exist"

        creation_time = os.path.getctime(file_path)
        file_size = os.path.getsize(file_path)
        last_access_time = os.path.getatime(file_path)
        last_modified_time = os.path.getmtime(file_path)

        return {
            "file_name": file_path.name,
            "file_path": str(file_path),
            "creation_time": datetime.datetime.fromtimestamp(creation_time).isoformat(),
            "file_size_bytes": file_size,
            "last_access_time": datetime.datetime.fromtimestamp(last_access_time).isoformat(),
            "last_modified_time": datetime.datetime.fromtimestamp(last_modified_time).isoformat()
        }
    except PermissionError:
        return "Permission Denied"
    except FileNotFoundError:
        return "File or Folder no longer exist"
    except NotADirectoryError:
        return "Given folder is not directory"
    except OSError as e:
        return f"File system error {e}"
    except Exception as e:
        return f'Error: {type(e).__name__}: {str(e)}'
    except Exception as e:
        return f"Error: {type(e).__name__} : {str(e)}"

        

@mcp.tool()
def search_files(folder_name: str, file_to_be_searched: str):
    """Find files with an exact file name, searching inside a folder and all its subfolders."""
    try:
        if BASE_PATH is None or not BASE_PATH.is_dir():
                return "Base path is not defined"
        
        path = (BASE_PATH / folder_name).resolve()
        if not path.is_relative_to(BASE_PATH):
            return "Access Denied: outside base directory"

        if not os.path.isdir(path):
            return "Folder does not exist"
        results = [os.path.join(root,file)
                for root, dirs, files in os.walk(path)
                for file in files
                if file == file_to_be_searched]

        if not results:
            return "Files not found"

        return results

    except PermissionError:
        return "Permission Denied"
    except FileNotFoundError:
        return "File or Folder no longer exist"
    except NotADirectoryError:
        return "Given folder is not directory"
    except OSError as e:
        return f"File system error {e}"
    except Exception as e:
        return f'Error: {type(e).__name__}: {str(e)}'
    except Exception as e:
        return f"Error: {type(e).__name__} : {str(e)}"


@mcp.tool()
def search_files_by_extension(folder_name: str, extension_with_dot: str):
    """Find files by extension, such as .pdf or .txt, inside a folder and its subfolders. Include the dot."""
    try:
        if BASE_PATH is None or not BASE_PATH.is_dir():
            return "Base path is not defined"

        path = (BASE_PATH / folder_name).resolve()

        if not path.is_relative_to(BASE_PATH):
            return "Access Denied: Outside base directory"

        if not path.is_dir():
            return "Folder does not exist"


        results = [os.path.join(root,file)
                for root, dir, files in os.walk(path)
                for file in files
                if file.endswith(extension_with_dot)]

        if not results:
            return f"No file with {extension_with_dot} in the {folder_name}"

        return results
    except PermissionError:
        return "Permission Denied"
    except FileNotFoundError:
        return "File or Folder no longer exist"
    except NotADirectoryError:
        return "Given folder is not directory"
    except OSError as e:
        return f"File system error {e}"
    except Exception as e:
        return f'Error: {type(e).__name__}: {str(e)}'
    except Exception as e:
        return f"Error: {type(e).__name__} : {str(e)}"


@mcp.tool()
def search_files_by_name_keyword(folder_name: str, keyword: str):
    """Find files whose name contains a keyword, inside a folder and its subfolders."""
    try:
        if BASE_PATH is None or not BASE_PATH.is_dir():
                return "Base path is not defined"

        path = (BASE_PATH / folder_name).resolve()

        if not path.is_relative_to(BASE_PATH):
            return "Access Denied: Outside base directory"

        if not path.is_dir():
            return "Folder does not exist"   

        results = [os.path.join(root,file)
                for root, dir, files in os.walk(path)
                for file in files
                if keyword in file]

        if not results:
            return f"No file with {keyword} in {folder_name} exist"

        return results

    except PermissionError:
        return "Permission Denied"
    except FileNotFoundError:
        return "File or Folder no longer exist"
    except NotADirectoryError:
        return "Given folder is not directory"
    except OSError as e:
        return f"File system error {e}"
    except Exception as e:
        return f'Error: {type(e).__name__}: {str(e)}'
    except Exception as e:
        return f"Error: {type(e).__name__} : {str(e)}"


@mcp.tool()
def search_files_by_size(folder_name: str, min_size: int, max_size: int):
    """Find files whose size in bytes is between min_size and max_size, inside a folder and its subfolders."""
    try:
        if BASE_PATH is None or not BASE_PATH.is_dir():
                    return "Base path is not defined"

        path = (BASE_PATH / folder_name).resolve()

        if not path.is_relative_to(BASE_PATH):
            return "Access Denied: Outside base directory"

        if not path.is_dir():
            return "Folder does not exist"      

        results = [os.path.join(root,file)
                for root, dir, files in os.walk(path)
                for file in files
                if os.path.getsize(os.path.join(root,file)) >= min_size and
                os.path.getsize(os.path.join(root,file)) <= max_size]

        if not results:
            return "No such files exist"

        return results
    except PermissionError:
        return "Permission Denied"
    except FileNotFoundError:
        return "File or Folder no longer exist"
    except NotADirectoryError:
        return "Given folder is not directory"
    except OSError as e:
        return f"File system error {e}"
    except Exception as e:
        return f'Error: {type(e).__name__}: {str(e)}'
    except Exception as e:
        return f"Error: {type(e).__name__} : {str(e)}"

    
@mcp.tool()
def search_files_by_date_range(
    folder_name: str,
    start_date: str,
    end_date: str,
    timestamp_type: str
):
    """Find files created or modified between start_date and end_date (YYYY-MM-DD). 
    timestamp_type must be 'created' or 'modified'."""
    try:
        if BASE_PATH is None or not BASE_PATH.is_dir():
                        return "Base path is not defined"

        path = (BASE_PATH / folder_name).resolve()

        if not path.is_relative_to(BASE_PATH):
            return "Access Denied: Outside base directory"

        if not path.is_dir():
            return "Folder does not exist"
        try:
            start_date = datetime.datetime.strptime(start_date,"%Y-%m-%d")
            end_date = datetime.datetime.strptime(end_date,"%Y-%m-%d")
        except ValueError:
            return "Invalid date format. Use YYYY-MM-DD"

        if start_date > end_date:
            return "Start date cannot be after end date"

        timestamp_type = timestamp_type.lower()
        results = []
        if timestamp_type == "modified":
            for root, dir, files in os.walk(path):
                for file in files:
                    file_path = os.path.join(root,file)
                    file_date = datetime.datetime.fromtimestamp(os.path.getmtime(file_path))

                    if start_date <= file_date <= end_date:
                        results.append(file_path)
        elif timestamp_type == "created":
            for root, dir, files in os.walk(path):
                for file in files:
                    file_path = os.path.join(root,file)
                    file_date = datetime.datetime.fromtimestamp(os.path.getctime(file_path))

                    if start_date <= file_date < end_date + datetime.timedelta(days = 1):
                        results.append(file_path)
        else:
            return """Invalid timestamp type. Valid timestamp type are "created" and "modified"."""

        if not results:
            return """No files found in given date range"""

        return results
    except PermissionError:
        return "Permission Denied"
    except FileNotFoundError:
        return "File or Folder no longer exist"
    except NotADirectoryError:
        return "Given folder is not directory"
    except OSError as e:
        return f"File system error {e}"
    except Exception as e:
        return f'Error: {type(e).__name__}: {str(e)}'
    except Exception as e:
        return f"Error: {type(e).__name__} : {str(e)}"

@mcp.tool()
def search_files_by_access_date(folder_name: str,
                                start_date: str,
                                end_date: str):

    """Find files last accessed between start_date and end_date (YYYY-MM-DD)."""
    try:
        if BASE_PATH is None or not BASE_PATH.is_dir():
            return "Base path is not defined"

        path = (BASE_PATH / folder_name).resolve()

        if not path.is_relative_to(BASE_PATH):
            return "Access Denied: Outside base directory"

        if not path.is_dir():
            return "Folder does not exist"   

        try:
            start_date = datetime.datetime.strptime(start_date,"%Y-%m-%d")
            end_date = datetime.datetime.strptime(end_date,"%Y-%m-%d")
        except ValueError:
            return "Invalid date format. Use YYYY-MM-DD"

        if start_date > end_date:
            return "Start date cannot be after end date"

        results = []

        for root, dir, files in os.walk(path):
            for file in files:
                file_path = os.path.join(root,file)
                file_access_date = datetime.datetime.fromtimestamp(os.path.getatime(file_path))
                if start_date <= file_access_date < end_date + datetime.timedelta(days = 1):
                    results.append(file_path)

        if not results:
            return "No such files exist for given date ranges"

        return results
    except PermissionError:
        return "Permission Denied"
    except FileNotFoundError:
        return "File or Folder no longer exist"
    except NotADirectoryError:
        return "Given folder is not directory"
    except OSError as e:
        return f"File system error {e}"
    except Exception as e:
        return f'Error: {type(e).__name__}: {str(e)}'
    except Exception as e:
        return f"Error: {type(e).__name__} : {str(e)}"


@mcp.tool()
def get_all_files_metadata(folder_name: str):
    """Get size and timestamps for every file inside a folder and its subfolders."""
    
    try:
        if BASE_PATH is None or not BASE_PATH.is_dir():
            return "Base path is not defined"

        path = (BASE_PATH / folder_name).resolve()

        if not path.is_relative_to(BASE_PATH):
            return "Access Denied: Outside base directory"

        if not path.is_dir():
            return "Folder does not exist"     

        results = []

        for root, dir, files in os.walk(path):
            for file in files:
                file_path = os.path.join(root,file)
                creation_time = os.path.getctime(file_path)
                file_size = os.path.getsize(file_path)
                last_access_time = os.path.getatime(file_path)
                last_modified_time = os.path.getmtime(file_path)
                results.append({
                            "file_name": file,
                            "file_path": file_path,
                            "creation_time": datetime.datetime.fromtimestamp(creation_time).isoformat(),
                            "file_size_bytes": file_size,
                            "last_access_time": datetime.datetime.fromtimestamp(last_access_time).isoformat(),
                            "last_modified_time": datetime.datetime.fromtimestamp(last_modified_time).isoformat()
                        })

        if not results:
            return "No files metadata found"

        return results
    except PermissionError:
        return "Permission Denied"
    except FileNotFoundError:
        return "File or Folder no longer exist"
    except NotADirectoryError:
        return "Given folder is not directory"
    except OSError as e:
        return f"File system error {e}"
    except Exception as e:
        return f'Error: {type(e).__name__}: {str(e)}'
    except Exception as e:
        return f"Error: {type(e).__name__} : {str(e)}"




if __name__ == "__main__":
    mcp.run(
        transport = "stdio"
    )