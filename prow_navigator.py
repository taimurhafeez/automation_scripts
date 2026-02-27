#!/usr/bin/env python3
"""
Prow CI Navigator - Automates navigation through Prow CI results to find test failures.

Usage:
    python prow_navigator.py <prow_url>

Or run without arguments and it will try to get the URL from clipboard.
"""

import sys
import time
import re
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import TimeoutException, NoSuchElementException


def get_url_from_clipboard():
    """Try to get URL from clipboard."""
    try:
        import pyperclip
        url = pyperclip.paste()
        if 'prow.ci.openshift.org' in url:
            return url
    except ImportError:
        print("pyperclip not installed. Install with: pip install pyperclip")
    return None


def navigate_to_build_log(driver, start_url):
    """
    Navigate through Prow CI results to find build_log.txt with failures.

    Path: artifacts -> artifacts -> e2e-* folder -> tests -> build_log.txt
    """
    print(f"Starting navigation from: {start_url}")
    driver.get(start_url)

    # Wait for page to load
    wait = WebDriverWait(driver, 10)

    # Step 1: Click on "artifacts" link
    print("Step 1: Looking for 'artifacts' link...")
    try:
        artifacts_link = wait.until(
            EC.presence_of_element_located((By.LINK_TEXT, "Artifacts"))
        )
        artifacts_link.click()
        print("  ✓ Clicked on artifacts")
        time.sleep(1)
    except TimeoutException:
        print("  ✗ Could not find 'artifacts' link")
        return False

    # Step 2: Click on "artifacts" folder again
    print("Step 2: Looking for second 'artifacts' folder...")
    try:
        artifacts_folder = wait.until(
            EC.presence_of_element_located((By.LINK_TEXT, "artifacts/"))
        )
        artifacts_folder.click()
        print("  ✓ Clicked on artifacts folder")
        time.sleep(1)
    except TimeoutException:
        print("  ✗ Could not find second 'artifacts' folder")
        return False

    # Step 3: Click on folder starting with "e2e"
    print("Step 3: Looking for e2e-* folder...")
    try:
        # Find the e2e folder - retry a few times to handle stale element issues
        max_attempts = 3
        for attempt in range(max_attempts):
            try:
                # Wait for page to stabilize
                time.sleep(0.5)

                # Find all links and filter for e2e-*
                links = driver.find_elements(By.TAG_NAME, "a")
                e2e_link = None
                e2e_text = None

                for link in links:
                    text = link.text.strip()
                    if text.startswith("e2e") and text.endswith("/"):
                        e2e_text = text
                        print(f"  ✓ Found e2e folder: {text}")
                        # Use WebDriverWait for clickable element
                        clickable_link = wait.until(
                            EC.element_to_be_clickable((By.LINK_TEXT, text))
                        )
                        clickable_link.click()
                        print(f"  ✓ Clicked on {text}")
                        time.sleep(1)
                        break

                if e2e_text:
                    break  # Success, exit retry loop
                else:
                    print("  ✗ Could not find e2e-* folder")
                    return False

            except Exception as e:
                if attempt < max_attempts - 1:
                    print(f"  Retry attempt {attempt + 1}/{max_attempts} due to: {e}")
                    time.sleep(1)
                else:
                    raise

    except Exception as e:
        print(f"  ✗ Error finding e2e folder: {e}")
        return False

    # Step 4: Click on "test/" folder
    print("Step 4: Looking for 'test/' folder...")
    try:
        # Wait for element to be clickable
        test_link = wait.until(
            EC.element_to_be_clickable((By.LINK_TEXT, "test/"))
        )
        test_link.click()
        print("  ✓ Clicked on test folder")
        time.sleep(1)
    except TimeoutException:
        print("  ✗ Could not find 'test/' folder")
        return False
    except Exception as e:
        print(f"  ✗ Error clicking test folder: {e}")
        return False

    # Step 5: Click on "build-log.txt"
    print("Step 5: Looking for 'build-log.txt'...")
    try:
        build_log_link = wait.until(
            EC.element_to_be_clickable((By.LINK_TEXT, "build-log.txt"))
        )
        build_log_link.click()
        print("  ✓ Opened build-log.txt")
        time.sleep(2)
    except TimeoutException:
        print("  ✗ Could not find 'build-log.txt'")
        return False
    except Exception as e:
        print(f"  ✗ Error opening build log: {e}")
        return False

    return True


def search_and_highlight_failures(driver):
    """Search for 'FAIL:' in the page and highlight them."""
    print("\nSearching for 'FAIL:' in build log...")

    try:
        # Get the page source or text
        page_text = driver.find_element(By.TAG_NAME, "body").text

        # Count occurrences
        fail_count = page_text.count("FAIL:")
        print(f"Found {fail_count} occurrence(s) of 'FAIL:'")

        if fail_count == 0:
            print("No failures found! ✓")
            return

        # Use browser's find functionality to search and highlight
        # Press Ctrl+F to open find dialog
        driver.find_element(By.TAG_NAME, "body").send_keys(Keys.CONTROL, 'f')
        time.sleep(0.5)

        # Type 'FAIL:' in the search box
        # This is browser-dependent, so we'll use JavaScript instead
        script = """
        // Find all text nodes containing 'FAIL:'
        var walker = document.createTreeWalker(
            document.body,
            NodeFilter.SHOW_TEXT,
            null,
            false
        );

        var node;
        var textNodes = [];
        while(node = walker.nextNode()) {
            if(node.nodeValue.includes('FAIL:')) {
                textNodes.push(node);
            }
        }

        // Highlight each occurrence
        textNodes.forEach(function(node) {
            var text = node.nodeValue;
            var parent = node.parentNode;
            var frag = document.createDocumentFragment();
            var lastIdx = 0;
            var idx;

            while((idx = text.indexOf('FAIL:', lastIdx)) !== -1) {
                // Add text before match
                if(idx > lastIdx) {
                    frag.appendChild(document.createTextNode(text.substring(lastIdx, idx)));
                }

                // Add highlighted match
                var span = document.createElement('span');
                span.style.backgroundColor = 'yellow';
                span.style.color = 'red';
                span.style.fontWeight = 'bold';
                span.style.padding = '2px 4px';
                span.textContent = 'FAIL:';
                frag.appendChild(span);

                lastIdx = idx + 5; // Length of 'FAIL:'
            }

            // Add remaining text
            if(lastIdx < text.length) {
                frag.appendChild(document.createTextNode(text.substring(lastIdx)));
            }

            parent.replaceChild(frag, node);
        });

        // Scroll to first occurrence
        var firstHighlight = document.querySelector('span[style*="background-color: yellow"]');
        if(firstHighlight) {
            firstHighlight.scrollIntoView({behavior: 'smooth', block: 'center'});
            firstHighlight.style.border = '3px solid red';
        }

        return textNodes.length;
        """

        highlighted = driver.execute_script(script)
        print(f"✓ Highlighted {highlighted} FAIL: occurrence(s)")
        print("✓ Scrolled to first failure")

        # Extract and print the actual failure lines
        print("\n" + "="*60)
        print("FAILURE LINES:")
        print("="*60)
        fail_lines = re.findall(r'.*FAIL:.*', page_text)
        for line in fail_lines[:20]:  # Show first 20 failures
            print(f"  {line.strip()}")
        if len(fail_lines) > 20:
            print(f"  ... and {len(fail_lines) - 20} more")
        print("="*60)

    except Exception as e:
        print(f"Error while searching for failures: {e}")


def main():
    """Main function."""
    # Get URL from command line or clipboard
    url = None
    if len(sys.argv) > 1:
        url = sys.argv[1]
    else:
        print("No URL provided, checking clipboard...")
        url = get_url_from_clipboard()

    if not url:
        print("\nUsage: python prow_navigator.py <prow_url>")
        print("\nExample:")
        print("  python prow_navigator.py https://prow.ci.openshift.org/view/gs/test-platform-results/pr-logs/pull/...")
        print("\nOr copy the URL to clipboard and run without arguments.")
        sys.exit(1)

    if 'prow.ci.openshift.org' not in url:
        print("Error: URL doesn't appear to be a Prow CI URL")
        sys.exit(1)

    print("Starting Prow Navigator...")
    print(f"Target URL: {url}\n")

    # Initialize the browser
    print("Initializing browser...")
    options = webdriver.ChromeOptions()
    # Comment out the next line if you want to see the browser window
    # options.add_argument('--headless')

    try:
        driver = webdriver.Chrome(options=options)
        driver.maximize_window()

        # Navigate through the structure
        if navigate_to_build_log(driver, url):
            search_and_highlight_failures(driver)
            print("\n✓ Navigation complete! Browser will stay open for review.")
            print("Press Enter to close the browser...")
            input()
        else:
            print("\n✗ Navigation failed!")
            print("Browser will stay open for inspection. Press Enter to close...")
            input()

    except Exception as e:
        print(f"\nError: {e}")
        print("\nMake sure you have Chrome and chromedriver installed.")
        print("Install with: pip install selenium")
        print("And download chromedriver from: https://chromedriver.chromium.org/")
        sys.exit(1)

    finally:
        if 'driver' in locals():
            driver.quit()


if __name__ == "__main__":
    main()
