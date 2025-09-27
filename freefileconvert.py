import requests
import time
import os
import json
from bs4 import BeautifulSoup

# --- CONFIGURATION ---
BASE_URL = "https://www.freefileconvert.com"
FILE_PATH = r"C:\Users\My computer.DESKTOP-I6I43CB\Downloads\The Love Hypothesis (Ali Hazelwood) (Z-Library).epub"
OUTPUT_FORMAT = "md"
DOWNLOAD_PATH = "./" # Saves the file in the same directory as the script
# --- END OF CONFIGURATION ---


def upload_and_download():
    """
    Handles the entire process of uploading a file to freefileconvert.com, 
    polling for conversion status, and downloading the final result.
    """
    if not os.path.exists(FILE_PATH):
        print(f"Error: The file '{FILE_PATH}' does not exist.")
        return

    # Use a session to persist cookies
    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        "X-Requested-With": "XMLHttpRequest", # Simulate an AJAX request
        "Referer": f"{BASE_URL}/"
    })

    try:
        # --- Step 1: Get CSRF token and the precise upload URL ---
        print(f"[*] Accessing {BASE_URL} to get session and CSRF token...")
        main_page_response = session.get(BASE_URL)
        main_page_response.raise_for_status()

        soup = BeautifulSoup(main_page_response.text, 'html.parser')

        # Find the CSRF token from the hidden input field
        csrf_token_tag = soup.find('input', {'name': '_token'})
        if not csrf_token_tag or not csrf_token_tag.get('value'):
            print("Error: Could not find CSRF token (_token) in the form.")
            return
        csrf_token = csrf_token_tag['value']
        print(f"[+] Found CSRF Token: {csrf_token[:10]}...")
        
        # Find the upload form to get the action URL
        upload_form = soup.find('form', {'id': 'file-input-form'})
        if not upload_form or not upload_form.get('action'):
            print("Error: Could not find the file upload form or its action URL.")
            return
        upload_url = upload_form['action']
        print(f"[+] Found Upload URL: {upload_url}")

        # --- Step 2: Prepare and upload the file ---
        file_name = os.path.basename(FILE_PATH)
        
        # The CSRF token must be sent as part of the form data
        form_data = {
            '_token': (None, csrf_token),
            'output_format': (None, OUTPUT_FORMAT),
        }
        
        files_payload = {
            'input_files[]': (file_name, open(FILE_PATH, 'rb'))
        }

        print(f"\n[*] Uploading '{file_name}' to be converted to '{OUTPUT_FORMAT}'...")
        upload_response = session.post(upload_url, data=form_data, files=files_payload)
        upload_response.raise_for_status()
        
        upload_json = upload_response.json()

        if upload_json.get('status') != 'success':
            print(f"Error during upload: {upload_json.get('error', 'Unknown error')}")
            return
        
        file_id = upload_json.get('ids')
        if not file_id:
            print("Error: Server did not return a file ID after upload.")
            return
            
        # ==============================================================================
        # THE FIX IS HERE: Use the "/file/" path for the status page URL.
        # ==============================================================================
        status_page_url = f"{BASE_URL}/file/{file_id}"
        print(f"[+] Upload successful! Polling status at: {status_page_url}/status")

        # --- Step 3: Poll for conversion status ---
        status_url = f"{status_page_url}/status"
        max_polls = 60  # Timeout after 5 minutes (60 polls * 5 seconds)
        poll_count = 0

        while poll_count < max_polls:
            print(f"[*] Checking conversion status (attempt {poll_count + 1}/{max_polls})...")
            status_response = session.get(status_url)
            
            # This site sometimes returns a 500 error briefly before the status is ready.
            # We will handle it gracefully and retry.
            if status_response.status_code != 200:
                print(f"    - Received status {status_response.status_code}. Retrying in 5 seconds...")
                time.sleep(5)
                poll_count += 1
                continue
            
            status_json = status_response.json()
            
            current_status = status_json.get('status', 'unknown').lower()
            print(f"    - Status: {current_status.capitalize()}")

            if current_status == 'success':
                print("[+] Conversion successful!")
                break
            elif current_status in ['failed', 'deleted', 'timeout']:
                print(f"Error: Conversion failed with status '{current_status}'.")
                return
            
            poll_count += 1
            time.sleep(5) # Wait 5 seconds before polling again
        else:
            print("Error: Polling timed out. The conversion is taking too long.")
            return

        # --- Step 4: Download the converted file ---
        download_url = f"{status_page_url}/download"
        print(f"[*] Downloading converted file from: {download_url}")
        
        with session.get(download_url, stream=True) as r:
            r.raise_for_status()
            
            content_disposition = r.headers.get('content-disposition')
            if content_disposition:
                try:
                    # A more robust way to handle quoted and unquoted filenames
                    filename_part = content_disposition.split('filename=')[1]
                    final_filename = filename_part.strip().strip('"')
                except IndexError:
                    final_filename = f"{os.path.splitext(file_name)[0]}.{OUTPUT_FORMAT}"
            else:
                final_filename = f"{os.path.splitext(file_name)[0]}.{OUTPUT_FORMAT}"

            download_file_path = os.path.join(DOWNLOAD_PATH, final_filename)

            with open(download_file_path, 'wb') as f:
                for chunk in r.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            print(f"\n[SUCCESS] File successfully downloaded and saved as '{download_file_path}'")

    except requests.exceptions.RequestException as e:
        print(f"\nAn HTTP error occurred: {e}")
    except (KeyError, json.JSONDecodeError) as e:
        print(f"\nError processing server response: {e}")
    except Exception as e:
        print(f"\nAn unexpected error occurred: {e}")


if __name__ == "__main__":
    upload_and_download()