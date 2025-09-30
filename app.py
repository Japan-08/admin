import streamlit as st
import requests
import json
import pandas as pd
import re
from typing import List, Dict, Any
import io

# Define the URL of your FastAPI backend.
API_URL = "http://localhost:8000/recursive-crawl"

# --- Streamlit Page Configuration ---
st.set_page_config(
    page_title="Recursive Web Crawler",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("Web Crawler")
st.write("Enter URLs to start crawling and specify the maximum depth.")
st.markdown("---")



def display_error(error_message: str):
    """Displays an error message in a styled warning box."""
    st.markdown("---")
    st.error(error_message)


def display_info(message: str):
    """Displays an info message in a styled info box."""
    st.markdown("---")
    st.info(message)


def parse_urls(urls_string: str) -> List[str]:
    """Parses a string of new-line separated URLs into a list."""
    return [url.strip() for url in urls_string.split('\n') if url.strip()]


def display_results(results: List[Dict[str, Any]]):
    """
    Displays the crawl results in a structured format, showing only title and clean content.
    All links and URLs are removed from the displayed content.
    """
    st.markdown("---")
    st.subheader("Crawl Results")
    st.success(f"Found {len(results)} pages in total.")

    for page_data in results:
        # Safely extract URL, title, and content with default values
        url = page_data.get('url', 'URL not found')
        metadata = page_data.get('metadata', {})
        title = metadata.get('title', 'No Title Found')
        content = page_data.get('content', 'No Content Found')

        # Use a more comprehensive regular expression to remove all links and URLs
        url_pattern = re.compile(r'https?://\S+|www\.\S+|\[.*?\]\(.*?\)')
        cleaned_content = url_pattern.sub('', content)

        with st.expander(f"**{url}**"):
            st.subheader(f"Title: {title}")
            st.write("---")
            st.write(cleaned_content)


def download_csv(data: List[Dict[str, Any]]) -> str:
    """
    Converts a list of dictionaries into a CSV string,
    excluding links with specific file extensions and using Pandas.
    """
    excluded_extensions = ('.png', '.jpg', '.jpeg', '.svg', '.mp4', '.pdf')
    filtered_data = []
    for item in data:
        url = item.get("url", "")
        # Check if the url ends with any of the excluded extensions (case-insensitive)
        if not url.lower().endswith(excluded_extensions):
            filtered_item = {
                "url": url,
                "content": item.get("content"),
                "metadata": json.dumps(item.get("metadata", {})),
                "crawl_date": item.get("crawl_date")
            }
            filtered_data.append(filtered_item)

    df = pd.DataFrame(filtered_data)
    buffer = io.StringIO()
    df.to_csv(buffer, index=False)
    return buffer.getvalue()


def download_json(data: List[Dict[str, Any]]) -> str:
    """Converts a list of dictionaries into a formatted JSON string, removing unwanted keys."""
    filtered_data = []
    for item in data:
        filtered_item = {
            "url": item.get("url"),
            "content": item.get("content"),
            "metadata": item.get("metadata", {}),
            "crawl_date": item.get("crawl_date")
        }
        filtered_data.append(filtered_item)

    return json.dumps(filtered_data, indent=4)


# --- User Input Form ---
with st.form(key='crawl_form'):
    st.subheader("Crawl Configuration")

    # Text area for multiple URLs
    urls_input = st.text_area(
        "Enter URLs (one per line):",
        placeholder="e.g. https://www.example.com",
        height=150
    )

    col1, col2 = st.columns(2)
    with col1:
        # Slider for maximum depth
        max_depth = st.slider(
            "Maximum Crawling Depth:",
            min_value=0,
            max_value=5,
            value=1
        )

    with col2:
        # Text input for file type filters
        ignore_file_extensions = st.text_input(
            "Ignore File Extensions (comma-separated):",
            placeholder="e.g. pdf, png, jpg"
        )

    st.markdown("---")
    st.subheader("Advanced Configuration")

    # Text input for exclusion patterns
    exclusion_patterns = st.text_area(
        "Exclusion URL Patterns (one regex pattern per line):",
        placeholder="e.g. .*/login.*",
        height=100
    )

    # Text input for user-agent
    user_agent = st.text_input(
        "Custom User-Agent:",
        placeholder="e.g. Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
    )

    # Submit button for the form
    submit_button = st.form_submit_button(label='Start Crawling')

# --- Main Logic to Handle Crawl Request ---
if submit_button:
    urls_list = parse_urls(urls_input)
    exclusion_patterns_list = parse_urls(exclusion_patterns)
    ignore_file_extensions_list = [ext.strip() for ext in ignore_file_extensions.split(',') if ext.strip()]

    if not urls_list:
        st.warning("Please enter at least one URL.")
    else:
        st.info(f"Crawling started for {len(urls_list)} URL(s) with depth {max_depth}")
        payload = {
            "urls": urls_list,
            "max_depth": max_depth,
            "ignore_file_extensions": ignore_file_extensions_list,
            "exclusion_patterns": exclusion_patterns_list,
            "user_agent": user_agent
        }

        try:
            with st.spinner("Please wait, crawling in progress..."):
                response = requests.post(API_URL, json=payload)

            if response.status_code == 200:
                crawl_results_dict = response.json()
                crawled_data = crawl_results_dict.get("crawled_data", [])
                timeout_errors = crawl_results_dict.get("timeout_errors", [])
                aborted_errors = crawl_results_dict.get("aborted_errors", [])

                # Display timeout errors
                if timeout_errors:
                    st.warning("⚠️ The following URLs timed out and could not be crawled:")
                    for url in timeout_errors:
                        st.code(url)

                # Display aborted errors
                if aborted_errors:
                    st.warning("⚠️ The following URLs were direct file links and could not be crawled:")
                    for url in aborted_errors:
                        st.code(url)

                if crawled_data:
                    # display_results(crawled_data)  # This line has been commented out
                    st.success("Crawl completed successfully! You can download the results below.")

                    csv_data = download_csv(crawled_data)
                    st.download_button(
                        label="Download as CSV",
                        data=csv_data,
                        file_name="crawl_results.csv",
                        mime="text/csv",
                    )

                    json_data = download_json(crawled_data)
                    st.download_button(
                        label="Download as JSON",
                        data=json_data,
                        file_name="crawl_results.json",
                        mime="application/json",
                    )
                else:
                    st.info("No pages were crawled successfully.")

            elif response.status_code == 504:
                error_detail = response.json().get("detail", "All provided URLs failed.")
                display_error(f"Gateway Timeout Error (504): {error_detail}")
            elif response.status_code == 404:
                display_error("The backend API endpoint was not found. Please check the URL.")
            elif response.status_code >= 500:
                error_detail = response.json().get("detail", "Unknown server error.")
                display_error(f"Server Error {response.status_code}: {error_detail}")
            else:
                error_detail = response.json().get("detail", "Unknown client error.")
                display_error(f"Error {response.status_code}: {error_detail}")

        except requests.exceptions.ConnectionError:
            display_error(
                "Connection Error: Could not connect to the FastAPI backend. "
                "Please make sure the backend server is running and accessible."
            )
        except requests.exceptions.Timeout:
            display_error(
                "Timeout Error: The request to the API took too long to complete. "
                "The server may be overloaded or the pages are very slow to load."
            )
        except json.JSONDecodeError:
            display_error("The server returned an invalid JSON response.")
        except Exception as e:
            display_error(f"An unexpected error occurred: {e}")