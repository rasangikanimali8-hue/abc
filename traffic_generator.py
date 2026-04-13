import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import threading
import time
import random
import json
import os
import sys
import socket
import requests
import subprocess
import shutil
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import TimeoutException, WebDriverException
from fake_useragent import UserAgent
import logging
from datetime import datetime
import queue
import warnings

# Suppress warnings
warnings.filterwarnings("ignore")

# Suppress selenium logging
logging.getLogger('selenium').setLevel(logging.CRITICAL)
logging.getLogger('urllib3').setLevel(logging.CRITICAL)

# Note: Chrome console output suppression disabled for debugging

class TrafficGenerator:
    def __init__(self, root):
        self.root = root
        self.root.title("Traffic Generator")
        self.root.geometry("1000x800")
        self.root.minsize(900, 700)
        
                
        # Configuration - detect Chrome and ChromeDriver paths
        self.chrome_path = self.detect_chrome_path()
        self.chromedriver_path = self.detect_chromedriver_path()
        
        # State variables
        self.is_running = False
        self.total_requests = 0
        self.current_batch = 0
        self.active_drivers = []
        self.active_threads = []
        self.log_queue = queue.Queue()
        self.batch_requests = 0  # Track requests in current batch
        
        # Settings file
        self.settings_file = "traffic_generator_settings.json"
        
        # Setup GUI
        self.setup_gui()
        self.load_settings()
        
        # Start log updater
        self.update_log_display()
        
        # Log detected paths
        self.log_message(f"Chrome path: {self.chrome_path}")
        self.log_message(f"ChromeDriver path: {self.chromedriver_path}")
        
    def setup_gui(self):
        # Simple, stable layout
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # URL Configuration Section
        config_frame = ttk.LabelFrame(main_frame, text="Configuration", padding="10")
        config_frame.pack(fill=tk.X, pady=5)
        
        # Concurrent tabs
        ttk.Label(config_frame, text="Concurrent Tabs:").grid(row=0, column=0, sticky=tk.W, padx=5, pady=2)
        self.concurrent_tabs_var = tk.StringVar(value="5")
        ttk.Entry(config_frame, textvariable=self.concurrent_tabs_var, width=10).grid(row=0, column=1, sticky=tk.W, padx=5, pady=2)
        
        # Control buttons
        button_frame = ttk.Frame(config_frame)
        button_frame.grid(row=1, column=0, columnspan=2, pady=5)
        
        self.start_button = ttk.Button(button_frame, text="Start", command=self.start_traffic)
        self.start_button.pack(side=tk.LEFT, padx=5)
        
        self.stop_button = ttk.Button(button_frame, text="Stop", command=self.stop_traffic, state=tk.DISABLED)
        self.stop_button.pack(side=tk.LEFT, padx=5)
        
        ttk.Button(button_frame, text="Force Close", command=self.force_close_all).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Load URLs", command=self.load_urls).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Save URLs", command=self.save_urls).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Clear URLs", command=self.clear_urls).pack(side=tk.LEFT, padx=5)
        
        # Status
        self.status_label = ttk.Label(config_frame, text="Status: Ready", font=("Arial", 10, "bold"))
        self.status_label.grid(row=2, column=0, columnspan=2, pady=5)
        
        # URLs Section
        url_frame = ttk.LabelFrame(main_frame, text="Target URLs", padding="10")
        url_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        # Create scrollable text widget for URLs
        self.url_text = scrolledtext.ScrolledText(url_frame, height=20, width=80)
        self.url_text.pack(fill=tk.BOTH, expand=True)
        
        # Add some placeholder text
        self.url_text.insert(tk.END, "Enter one URL per line:\n")
        self.url_text.insert(tk.END, "https://example1.com\n")
        self.url_text.insert(tk.END, "https://example2.com\n")
        self.url_text.insert(tk.END, "https://example3.com\n")
        
        # Statistics
        self.stats_label = ttk.Label(main_frame, text="Total Requests: 0 | Active Tabs: 0")
        self.stats_label.pack(pady=5)
        
        # Log
        log_frame = ttk.LabelFrame(main_frame, text="Activity Log", padding="10")
        log_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=10, width=80)
        self.log_text.pack(fill=tk.BOTH, expand=True)
        
    def log_message(self, message):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] {message}"
        self.log_queue.put(log_entry)
        
    def update_log_display(self):
        try:
            while True:
                message = self.log_queue.get_nowait()
                self.log_text.insert(tk.END, message + "\n")
                self.log_text.see(tk.END)
        except queue.Empty:
            pass
        finally:
            self.root.after(100, self.update_log_display)
            
    def save_settings(self):
        # Get URLs from text widget (optimized)
        url_content = self.url_text.get("1.0", tk.END)
        urls = []
        for line in url_content.split('\n'):
            line = line.strip()
            if line and not line.startswith('#'):
                urls.append(line)
        
        settings = {
            "urls": urls,
            "concurrent_tabs": self.concurrent_tabs_var.get()
        }
        try:
            with open(self.settings_file, 'w') as f:
                json.dump(settings, f)
        except Exception as e:
            self.log_message(f"Error saving settings: {e}")
            
    def load_settings(self):
        if os.path.exists(self.settings_file):
            try:
                with open(self.settings_file, 'r') as f:
                    settings = json.load(f)
                    urls = settings.get("urls", [])
                    self.concurrent_tabs_var.set(settings.get("concurrent_tabs", "5"))
                    
                    # Load URLs into text widget (optimized)
                    if urls:
                        url_text = "# Enter one URL per line:\n" + "\n".join(urls) + "\n"
                        self.url_text.delete("1.0", tk.END)
                        self.url_text.insert("1.0", url_text)
            except Exception as e:
                self.log_message(f"Error loading settings: {e}")
                
    def detect_chrome_path(self):
        """Detect Chrome executable path for Ubuntu/Windows"""
        # Check if Chrome is already in PATH
        chrome_in_path = shutil.which('google-chrome') or shutil.which('chrome') or shutil.which('chromium-browser') or shutil.which('chromium')
        if chrome_in_path:
            return chrome_in_path
        
        # Ubuntu/Debian Chrome paths
        ubuntu_paths = [
            '/usr/bin/google-chrome',
            '/usr/bin/chromium-browser',
            '/usr/bin/chromium',
            '/snap/bin/chromium',
            '/opt/google/chrome/google-chrome',
            '/usr/local/bin/chrome',
            '/usr/local/bin/chromium'
        ]
        
        for path in ubuntu_paths:
            if os.path.exists(path):
                return path
        
        # Windows fallback
        windows_paths = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            r"C:\Users\%USERNAME%\AppData\Local\Google\Chrome\Application\chrome.exe"
        ]
        
        for path in windows_paths:
            expanded_path = os.path.expandvars(path)
            if os.path.exists(expanded_path):
                return expanded_path
        
        # Default fallback
        return 'google-chrome'
    
    def detect_chromedriver_path(self):
        """Detect ChromeDriver path for Ubuntu/Windows"""
        # Check if ChromeDriver is already in PATH
        chromedriver_in_path = shutil.which('chromedriver')
        if chromedriver_in_path:
            return chromedriver_in_path
        
        # Ubuntu/Debian ChromeDriver paths
        ubuntu_paths = [
            '/usr/bin/chromedriver',
            '/usr/local/bin/chromedriver',
            '/snap/bin/chromedriver',
            '/opt/chromedriver/chromedriver'
        ]
        
        for path in ubuntu_paths:
            if os.path.exists(path):
                return path
        
        # Windows fallback
        windows_paths = [
            r"C:\Program Files\Google\Chrome\Application\chromedriver.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chromedriver.exe",
            r"C:\Users\%USERNAME%\AppData\Local\Google\Chrome\Application\chromedriver.exe"
        ]
        
        for path in windows_paths:
            expanded_path = os.path.expandvars(path)
            if os.path.exists(expanded_path):
                return expanded_path
        
        # Default fallback
        return 'chromedriver'
    
    def get_free_port(self):
        """Get a free port to avoid conflicts"""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(('', 0))
            s.listen(1)
            port = s.getsockname()[1]
        return port
                
    def create_driver_options(self, user_agent=None):
        options = Options()
        
        # Set Chrome executable path
        options.binary_location = self.chrome_path
        
        # Performance and stability options
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--disable-extensions")
        options.add_argument("--disable-plugins")
        options.add_argument("--disable-web-security")
        options.add_argument("--disable-features=VizDisplayCompositor")
        options.add_argument("--disable-ipc-flooding-protection")
        options.add_argument("--disable-background-timer-throttling")
        options.add_argument("--disable-backgrounding-occluded-windows")
        options.add_argument("--disable-renderer-backgrounding")
        options.add_argument("--disable-features=TranslateUI")
        options.add_argument("--disable-software-rasterizer")
        options.add_argument("--disable-accelerated-2d-canvas")
        options.add_argument("--disable-accelerated-jpeg-decoding")
        options.add_argument("--disable-accelerated-video-decode")
        options.add_argument("--disable-gpu")
        options.add_argument("--disable-gpu-sandbox")
        options.add_argument("--disable-gl-drawing-for-tests")
        options.add_argument("--disable-background-networking")
        options.add_argument("--disable-default-apps")
        options.add_argument("--disable-sync")
        options.add_argument("--disable-translate")
        options.add_argument("--hide-scrollbars")
        options.add_argument("--mute-audio")
        options.add_argument("--no-first-run")
        options.add_argument("--safebrowsing-disable-auto-update")
        options.add_argument("--ignore-certificate-errors")
        options.add_argument("--ignore-ssl-errors")
        options.add_argument("--ignore-certificate-errors-spki-list")
        options.add_argument("--disable-logging")
        options.add_argument("--disable-permissions-api")
        options.add_argument("--disable-notifications")
        options.add_argument("--disable-geolocation")
        
        # Ubuntu/Linux specific options
        if sys.platform.startswith('linux'):
            options.add_argument("--disable-features=UseOzonePlatform")
            options.add_argument("--disable-features=Vulkan")
            options.add_argument("--disable-features=WaylandWindowDecoration")
            options.add_argument("--disable-features=IsolateOrigins")
            options.add_argument("--disable-features=SitePerProcess")
            options.add_argument("--single-process")  # For better stability on some Linux systems
            options.add_argument("--disable-features=AudioServiceOutOfProcess")
        
        # Suppress console output
        options.add_argument("--log-level=3")  # Only fatal errors
        options.add_argument("--silent")
        
        # Random remote debugging port to avoid conflicts
        random_port = self.get_free_port()
        options.add_argument(f"--remote-debugging-port={random_port}")
        
        options.add_experimental_option("excludeSwitches", ["enable-automation", "enable-logging"])
        options.add_experimental_option('useAutomationExtension', False)
        
        # Private/incognito mode
        options.add_argument("--incognito")
        
        # Optimized resource blocking - only block heavy resources, keep JS/CSS
        prefs = {
            "profile.managed_default_content_settings.images": 2,  # Block images for speed
            "profile.managed_default_content_settings.javascript": 1,  # Enable JS for view counting
            "profile.managed_default_content_settings.css": 1,       # Enable CSS for rendering
            "profile.managed_default_content_settings.plugins": 2,   # Block plugins
            "profile.managed_default_content_settings.popups": 2,    # Block popups
            "profile.managed_default_content_settings.geolocation": 2,
            "profile.managed_default_content_settings.notifications": 2,
            "profile.managed_default_content_settings.media_stream": 2,
            "profile.managed_default_content_settings.fonts": 2,      # Block custom fonts
            "profile.managed_default_content_settings.webgl": 2,     # Block WebGL
            "profile.managed_default_content_settings.videos": 2,    # Block videos
            "profile.managed_default_content_settings.audio": 2,     # Block audio
            "profile.managed_default_content_settings.background_sync": 2,  # Block background sync
            "profile.managed_default_content_settings.protected_content": 1,  # Allow protected content
            "profile.default_content_setting_values": {
                "images": 2,          # Block images
                "javascript": 1,      # Enable JavaScript for view counting
                "css": 1,            # Enable CSS for rendering
                "plugins": 2,         # Block plugins
                "popups": 2,          # Block popups
                "geolocation": 2,
                "notifications": 2,
                "media_stream": 2,
                "fonts": 2,          # Block custom fonts
                "webgl": 2,          # Block WebGL
                "videos": 2,         # Block videos
                "audio": 2,          # Block audio
                "background_sync": 2,  # Block background sync
                "protected_content": 1,  # Allow protected content
            }
        }
        options.add_experimental_option("prefs", prefs)
        
        # Set user agent
        if user_agent:
            options.add_argument(f"--user-agent={user_agent}")
            
        # Headless mode enabled
        options.add_argument("--headless")
        
        return options
        
    
    def get_random_user_agent(self):
        try:
            ua = UserAgent()
            browsers = ['chrome', 'firefox', 'safari', 'edge']
            return getattr(ua, random.choice(browsers))
        except:
            # Fallback user agents
            user_agents = [
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Firefox/121.0",
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Edge/120.0.0.0"
            ]
            return random.choice(user_agents)
            
    def simulate_human_behavior(self, driver, is_headless=True):
        try:
            # Random initial wait to simulate human reading time
            initial_wait = random.uniform(1.0, 3.0)
            time.sleep(initial_wait)
            
            # In headless mode, only simulate delays (no mouse movements, clicks, or scrolls)
            if is_headless:
                self.log_message("Headless mode - using simplified human behavior (delays only)")
                # Additional random delays to simulate human reading
                time.sleep(random.uniform(0.5, 2.0))
                # Sometimes wait a bit longer for more realism
                if random.random() > 0.7:  # 30% chance for extra delay
                    time.sleep(random.uniform(1.0, 2.0))
                return
            
            # Simulate mouse movements and scrolling (only in GUI mode)
            actions = ActionChains(driver)
            
            # Random scroll patterns (more realistic)
            scroll_patterns = random.randint(1, 3)
            for _ in range(scroll_patterns):
                if random.random() > 0.3:  # 70% chance to scroll
                    scroll_amount = random.randint(100, 500)
                    driver.execute_script(f"window.scrollBy(0, {scroll_amount});")
                    time.sleep(random.uniform(0.5, 1.5))
                    
                    # Sometimes scroll back up a bit
                    if random.random() > 0.6:  # 40% chance to scroll up
                        scroll_up = random.randint(50, 200)
                        driver.execute_script(f"window.scrollBy(0, -{scroll_up});")
                        time.sleep(random.uniform(0.3, 0.8))
            
            # Random mouse movements (relative movements to avoid bounds errors)
            if random.random() > 0.4:  # 60% chance to move mouse
                for _ in range(random.randint(1, 3)):
                    try:
                        # Use smaller relative movements to stay within bounds
                        x_offset = random.randint(-100, 100)
                        y_offset = random.randint(-100, 100)
                        actions.move_by_offset(x_offset, y_offset).perform()
                        time.sleep(random.uniform(0.1, 0.3))
                    except:
                        # If movement fails, reset mouse position and continue
                        try:
                            actions.move_to_element(driver.find_element(By.TAG_NAME, "body")).perform()
                        except:
                            pass
            
            # Random hover over elements
            if random.random() > 0.5:  # 50% chance to hover
                try:
                    hover_elements = driver.find_elements(By.CSS_SELECTOR, "a, button, input, [role='button']")
                    if hover_elements:
                        element = random.choice(hover_elements[:5])
                        if element.is_displayed():
                            actions.move_to_element(element).perform()
                            time.sleep(random.uniform(0.5, 1.0))
                except:
                    pass
            
            # Random clicks on elements (but not too often)
            if random.random() > 0.7:  # 30% chance to click
                try:
                    clickable_elements = driver.find_elements(By.CSS_SELECTOR, "a, button, [onclick], [role='button']")
                    if clickable_elements:
                        element = random.choice(clickable_elements[:8])  # More elements to choose from
                        if element.is_displayed() and element.is_enabled():
                            # Scroll to element first
                            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
                            time.sleep(random.uniform(0.3, 0.8))
                            
                            # Click the element
                            element.click()
                            time.sleep(random.uniform(0.5, 1.5))
                            
                            # Sometimes wait a bit after click to see what happens
                            if random.random() > 0.6:  # 40% chance to wait after click
                                time.sleep(random.uniform(1.0, 2.0))
                except:
                    pass
            
            # Random text selection (rare but human-like)
            if random.random() > 0.9:  # 10% chance to select text
                try:
                    text_elements = driver.find_elements(By.CSS_SELECTOR, "p, span, div, h1, h2, h3")
                    if text_elements:
                        element = random.choice(text_elements[:5])
                        if element.is_displayed() and element.text:
                            actions.move_to_element(element).click().perform()
                            time.sleep(random.uniform(0.2, 0.5))
                            
                            # Double click to select text
                            actions.double_click(element).perform()
                            time.sleep(random.uniform(0.5, 1.0))
                except:
                    pass
            
            # Final random wait before closing
            final_wait = random.uniform(0.5, 2.0)
            time.sleep(final_wait)
                
        except Exception as e:
            self.log_message(f"Human behavior simulation error: {e}")
            
    
    def visit_url(self, url, user_agent, thread_id, is_headless=True):
        driver = None
        try:
            # Create driver with unique options
            options = self.create_driver_options(user_agent)
            service = Service(self.chromedriver_path)
            driver = webdriver.Chrome(service=service, options=options)
            
            # Add to active drivers list
            self.active_drivers.append(driver)
            
            # Set page load timeout for full page loading
            driver.set_page_load_timeout(60)
            
            self.log_message(f"Tab {thread_id}: Visiting {url}")
            driver.get(url)
            
            # Wait for page to be fully loaded
            self.log_message(f"Tab {thread_id}: Waiting for full page load...")
            
            # Wait for body element
            WebDriverWait(driver, 60).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
            
            # Wait for page to be completely loaded (document.readyState == 'complete')
            WebDriverWait(driver, 60).until(
                lambda d: d.execute_script("return document.readyState") == "complete"
            )
            
            # Quick verification of page load
            try:
                # Check if page has meaningful content
                WebDriverWait(driver, 5).until(
                    lambda d: len(d.find_elements(By.TAG_NAME, "body")) > 0 and 
                           len(d.find_elements(By.TAG_NAME, "head")) > 0
                )
                
                # Quick check for iframes
                iframes = driver.find_elements(By.TAG_NAME, "iframe")
                if iframes:
                    self.log_message(f"Tab {thread_id}: Found {len(iframes)} iframes")
                    time.sleep(1)  # Brief wait for iframe content
                
            except Exception as e:
                self.log_message(f"Tab {thread_id}: Page load verification warning: {str(e)[:50]}...", "WARNING")
            
            # Get page title and verify full load
            title = driver.title
            page_source_length = len(driver.page_source)
            self.log_message(f"Tab {thread_id}: Page loaded - Title: {title}, Content: {page_source_length} bytes")
            
            # Count as successful request
            self.total_requests += 1
            self.batch_requests += 1
            
            # Simulate human behavior after page load (doesn't affect other tabs)
            self.log_message(f"Tab {thread_id}: Simulating human behavior...")
            self.simulate_human_behavior(driver, is_headless)
            
            self.log_message(f"Tab {thread_id}: Request completed with human simulation - closing")
            
            # Update statistics
            self.update_stats_display()
            
        except TimeoutException:
            self.log_message(f"Tab {thread_id}: Timeout waiting for full page load (60s)")
        except WebDriverException as e:
            self.log_message(f"Tab {thread_id}: WebDriver error: {e}")
        except Exception as e:
            self.log_message(f"Tab {thread_id}: Unexpected error: {e}")
        finally:
            if driver:
                try:
                    title = driver.title
                    self.log_message(f"Tab {thread_id}: Closing tab - Title: {title}")
                    driver.quit()
                    # Remove from active drivers list
                    if driver in self.active_drivers:
                        self.active_drivers.remove(driver)
                    # Update active tabs count
                    self.update_stats_display()
                except:
                    pass
                    
    def start_traffic(self):
        try:
            # Validate inputs
            concurrent_tabs = int(self.concurrent_tabs_var.get())
            
            if concurrent_tabs <= 0:
                messagebox.showerror("Error", "Please enter a positive value for concurrent tabs")
                return
            
            # Get URLs from text widget (optimized)
            url_content = self.url_text.get("1.0", tk.END)
            valid_urls = []
            for line in url_content.split('\n'):
                line = line.strip()
                if line and not line.startswith('#'):
                    valid_urls.append(line)
            
            if len(valid_urls) == 0:
                messagebox.showerror("Error", "Please enter at least one valid URL")
                return
                
            # Save settings
            self.save_settings()
            
            # Start traffic generation
            self.is_running = True
            self.total_requests = 0
            self.current_batch = 0
            self.batch_requests = 0
            self.active_drivers = []
            self.active_threads = []
            self.log_message(f"Starting multi-URL traffic generation with {len(valid_urls)} URLs")
            
            # Update UI
            self.start_button.config(state=tk.DISABLED)
            self.stop_button.config(state=tk.NORMAL)
            self.status_label.config(text="Status: Running")
            
            # Start worker thread
            threading.Thread(
                target=self.run_traffic_generation,
                args=(valid_urls, concurrent_tabs),
                daemon=True
            ).start()
            
        except ValueError:
            messagebox.showerror("Error", "Please enter valid numeric values")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to start: {e}")
            
    def run_traffic_generation(self, urls, concurrent_tabs):
        try:
            self.log_message(f"Starting multi-URL traffic generation with {len(urls)} URLs and {concurrent_tabs} concurrent tabs")
            self.log_message("Agent switching will occur every 10 URLs visited (mid-cycle allowed)")
            
            # Initialize current user agent
            current_user_agent = self.get_random_user_agent()
            self.log_message(f"Initial agent: {current_user_agent[:50]}...")
            
            # Calculate cycle information
            total_urls = len(urls)
            urls_per_cycle = total_urls
            batches_per_cycle = (total_urls + concurrent_tabs - 1) // concurrent_tabs  # Ceiling division
            
            self.log_message(f"URL cycle: {total_urls} URLs per cycle, {batches_per_cycle} batches per cycle")
            self.log_message(f"Cycling URLs {concurrent_tabs} by {concurrent_tabs} until end URL is reached")
            
            # Track URLs visited for agent switching
            urls_visited_since_switch = 0
            
            # Continuous loop until stop is pressed
            while self.is_running:
                try:
                    # Increment batch counter
                    self.current_batch += 1
                    self.batch_requests = 0
                    
                    # Calculate current cycle position
                    current_cycle_batch = (self.current_batch - 1) % batches_per_cycle
                    
                    self.log_message(f"Starting batch {self.current_batch} (Cycle batch {current_cycle_batch + 1}/{batches_per_cycle})")
                    
                    # Check if we need to switch agent (every 10 URLs, even mid-cycle)
                    urls_before_switch = 10
                    
                    if urls_visited_since_switch >= urls_before_switch:
                        current_user_agent = self.get_random_user_agent()
                        self.log_message(f"Switched to new agent after {urls_visited_since_switch} URLs: {current_user_agent[:50]}...")
                        urls_visited_since_switch = 0
                    
                    # Create and start all threads at once
                    threads = []
                    for i in range(concurrent_tabs):
                        if not self.is_running:
                            break
                        
                        # Calculate which URL to use for this batch
                        # Cycle through URLs sequentially until end, then start over
                        url_index = ((self.current_batch - 1) * concurrent_tabs + i) % total_urls
                        url = urls[url_index]
                        
                        # Each tab gets its own driver with fresh history when agent switches
                        user_agent_for_this_tab = current_user_agent
                        
                        thread = threading.Thread(
                            target=self.visit_url,
                            args=(url, user_agent_for_this_tab, f"Batch{self.current_batch}-Tab{i+1}", True)  # Pass headless mode flag
                        )
                        threads.append(thread)
                        self.active_threads.append(thread)
                        thread.start()
                        
                    # Update statistics immediately
                    self.update_stats_display()
                    
                    # Wait for all threads to complete (they close individually as they finish loading)
                    self.log_message(f"Waiting for all {concurrent_tabs} tabs to finish loading...")
                    for thread in threads:
                        thread.join()
                        if thread in self.active_threads:
                            self.active_threads.remove(thread)
                    
                    # Update URLs visited count
                    urls_visited_since_switch += self.batch_requests
                    
                    # Log batch completion
                    self.log_message(f"Batch {self.current_batch} completed - {self.batch_requests} requests - URLs since last switch: {urls_visited_since_switch}")
                    
                    # Check if we've reached the end of URL list
                    total_urls_visited = (self.current_batch - 1) * concurrent_tabs + self.batch_requests
                    if total_urls_visited >= total_urls:
                        self.log_message(f"Reached end of URL list ({total_urls} URLs). Starting new cycle...")
                        # Continue with next cycle, agent switching logic will handle fresh agents
                    
                    # Brief delay between batches
                    if self.is_running:
                        time.sleep(1.0)
                        
                except Exception as e:
                    self.log_message(f"Batch {self.current_batch} error: {e}")
                    if self.is_running:
                        time.sleep(1)  # Brief pause before retry
                    
            self.log_message(f"Traffic generation stopped - Total: {self.total_requests} requests in {self.current_batch} batches")
                    
        except Exception as e:
            self.log_message(f"Traffic generation error: {e}")
        finally:
            # Reset UI
            self.root.after(0, self.reset_ui)
            
    def stop_traffic(self):
        self.is_running = False
        self.log_message("Stopping traffic generation...")
        self.status_label.config(text="Status: Stopping...")
        
    def force_close_all(self):
        self.is_running = False
        self.log_message("Force closing all browsers...")
        
        # Force close all Chrome processes (use with caution)
        try:
            if sys.platform.startswith('linux'):
                # Ubuntu/Linux commands
                subprocess.run(['pkill', '-f', 'chrome'], capture_output=True)
                subprocess.run(['pkill', '-f', 'chromedriver'], capture_output=True)
                subprocess.run(['killall', 'chrome'], capture_output=True)
                subprocess.run(['killall', 'chromium'], capture_output=True)
                subprocess.run(['killall', 'chromedriver'], capture_output=True)
            else:
                # Windows fallback
                os.system("taskkill /f /im chrome.exe /t 2>nul")
                os.system("taskkill /f /im chromedriver.exe /t 2>nul")
            
            self.log_message("All Chrome processes terminated")
        except Exception as e:
            self.log_message(f"Error force closing: {e}")
            
        self.reset_ui()
        
    def update_stats_display(self):
        """Update the statistics display with current values"""
        self.root.after(0, lambda: self.stats_label.config(
            text=f"Total Requests: {self.total_requests} | Batch: {self.current_batch} | Batch Requests: {self.batch_requests} | Active Tabs: {len(self.active_drivers)}"
        ))
    
    def load_urls(self):
        """Load URLs from file"""
        from tkinter import filedialog
        filename = filedialog.askopenfilename(
            title="Load URLs",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        if filename:
            try:
                with open(filename, 'r') as f:
                    urls = []
                    for line in f:
                        line = line.strip()
                        if line:
                            urls.append(line)
                    
                    # Batch insert for better performance
                    if urls:
                        url_text = "# Loaded URLs:\n" + "\n".join(urls) + "\n"
                        self.url_text.delete("1.0", tk.END)
                        self.url_text.insert("1.0", url_text)
                    
                self.log_message(f"Loaded {len(urls)} URLs from {filename}")
            except Exception as e:
                self.log_message(f"Error loading URLs: {e}")
    
    def save_urls(self):
        """Save URLs to file"""
        from tkinter import filedialog
        filename = filedialog.asksaveasfilename(
            title="Save URLs",
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        if filename:
            try:
                url_content = self.url_text.get("1.0", tk.END)
                urls = []
                for line in url_content.split('\n'):
                    line = line.strip()
                    if line and not line.startswith('#'):
                        urls.append(line)
                
                # Batch write for better performance
                with open(filename, 'w') as f:
                    f.write('\n'.join(urls) + '\n')
                    
                self.log_message(f"Saved {len(urls)} URLs to {filename}")
            except Exception as e:
                self.log_message(f"Error saving URLs: {e}")
    
    def clear_urls(self):
        """Clear all URL fields"""
        self.url_text.delete("1.0", tk.END)
        self.url_text.insert(tk.END, "# Enter one URL per line:\n")
        self.log_message("Cleared all URL fields")
    
        
    def reset_ui(self):
        self.is_running = False
        self.start_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)
        self.status_label.config(text="Status: Ready")
        self.update_stats_display()
        self.log_message("Traffic generation stopped")

def main():
    root = tk.Tk()
    app = TrafficGenerator(root)
    root.mainloop()

if __name__ == "__main__":
    main()
