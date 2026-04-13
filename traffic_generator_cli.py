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
import warnings

# Suppress warnings
warnings.filterwarnings("ignore")

# Suppress selenium logging
logging.getLogger('selenium').setLevel(logging.CRITICAL)
logging.getLogger('urllib3').setLevel(logging.CRITICAL)

class TrafficGeneratorCLI:
    def __init__(self):
        print("=== Traffic Generator CLI Mode ===")
        print("Server-friendly version for Ubuntu/VPS deployment")
        print("=" * 50)
        
        # Configuration - detect Chrome and ChromeDriver paths (Linux only)
        self.chrome_path = self.detect_chrome_path()
        self.chromedriver_path = self.detect_chromedriver_path()
        
        # State variables
        self.is_running = False
        self.total_requests = 0
        self.current_batch = 0
        self.active_drivers = []
        self.active_threads = []
        self.batch_requests = 0  # Track requests in current batch
        
        # Settings file
        self.config_file = "config.json"
        
        # Load configuration
        self.load_config()
        
        # Log detected paths
        self.log_message(f"Chrome path: {self.chrome_path}")
        self.log_message(f"ChromeDriver path: {self.chromedriver_path}")
        
    def load_config(self):
        """Load configuration from config.json file"""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r') as f:
                    config = json.load(f)
                    self.urls = config.get("urls", [])
                    self.concurrent_tabs = config.get("concurrent_tabs", 5)
                    self.settings = config.get("settings", {
                        "max_requests_per_batch": 10,
                        "delay_between_batches": 1.0,
                        "page_load_timeout": 60,
                        "human_simulation": True
                    })
                    
                    if not self.urls:
                        self.log_message("No URLs found in config.json. Please add URLs to the file.")
                        sys.exit(1)
                        
                    self.log_message(f"Loaded {len(self.urls)} URLs from config.json")
                    self.log_message(f"Concurrent tabs: {self.concurrent_tabs}")
                    
            except Exception as e:
                self.log_message(f"Error loading config: {e}")
                sys.exit(1)
        else:
            self.log_message(f"Config file {self.config_file} not found. Creating default config...")
            self.create_default_config()
            sys.exit(0)
            
    def create_default_config(self):
        """Create a default config.json file"""
        default_config = {
            "urls": [
                "https://example1.com",
                "https://example2.com", 
                "https://example3.com"
            ],
            "concurrent_tabs": 5,
            "settings": {
                "max_requests_per_batch": 10,
                "delay_between_batches": 1.0,
                "page_load_timeout": 60,
                "human_simulation": True
            }
        }
        
        try:
            with open(self.config_file, 'w') as f:
                json.dump(default_config, f, indent=2)
            self.log_message(f"Created default {self.config_file}. Please edit it with your URLs and settings.")
        except Exception as e:
            self.log_message(f"Error creating config file: {e}")
            
    def log_message(self, message):
        """Print timestamped log message to terminal"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{timestamp}] {message}")
        sys.stdout.flush()  # Ensure immediate output
        
    def detect_chrome_path(self):
        """Detect Chrome executable path for Ubuntu/Linux only"""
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
        
        # Default fallback
        return 'google-chrome'
    
    def detect_chromedriver_path(self):
        """Detect ChromeDriver path for Ubuntu/Linux only"""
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
            
        # Headless mode enabled (required for VPS)
        options.add_argument("--headless=new")
        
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
            
            # Non-headless behavior (rarely used on servers)
            self.log_message("GUI mode - using full human behavior simulation")
            actions = ActionChains(driver)
            
            # Random scroll patterns
            scroll_patterns = random.randint(1, 3)
            for _ in range(scroll_patterns):
                if random.random() > 0.3:  # 70% chance to scroll
                    scroll_amount = random.randint(100, 500)
                    driver.execute_script(f"window.scrollBy(0, {scroll_amount});")
                    time.sleep(random.uniform(0.5, 1.5))
                    
                    if random.random() > 0.6:  # 40% chance to scroll up
                        scroll_up = random.randint(50, 200)
                        driver.execute_script(f"window.scrollBy(0, -{scroll_up});")
                        time.sleep(random.uniform(0.3, 0.8))
            
            # Random mouse movements
            if random.random() > 0.4:  # 60% chance to move mouse
                for _ in range(random.randint(1, 3)):
                    try:
                        x_offset = random.randint(-100, 100)
                        y_offset = random.randint(-100, 100)
                        actions.move_by_offset(x_offset, y_offset).perform()
                        time.sleep(random.uniform(0.1, 0.3))
                    except:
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
            
            # Random clicks on elements
            if random.random() > 0.7:  # 30% chance to click
                try:
                    clickable_elements = driver.find_elements(By.CSS_SELECTOR, "a, button, [onclick], [role='button']")
                    if clickable_elements:
                        element = random.choice(clickable_elements[:8])
                        if element.is_displayed() and element.is_enabled():
                            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
                            time.sleep(random.uniform(0.3, 0.8))
                            element.click()
                            time.sleep(random.uniform(0.5, 1.5))
                            
                            if random.random() > 0.6:  # 40% chance to wait after click
                                time.sleep(random.uniform(1.0, 2.0))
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
            
            # Set page load timeout
            page_timeout = self.settings.get("page_load_timeout", 60)
            driver.set_page_load_timeout(page_timeout)
            
            self.log_message(f"Tab {thread_id}: Visiting {url}")
            driver.get(url)
            
            # Wait for page to be fully loaded
            self.log_message(f"Tab {thread_id}: Waiting for full page load...")
            
            # Wait for body element
            WebDriverWait(driver, page_timeout).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
            
            # Wait for page to be completely loaded
            WebDriverWait(driver, page_timeout).until(
                lambda d: d.execute_script("return document.readyState") == "complete"
            )
            
            # Quick verification of page load
            try:
                WebDriverWait(driver, 5).until(
                    lambda d: len(d.find_elements(By.TAG_NAME, "body")) > 0 and 
                           len(d.find_elements(By.TAG_NAME, "head")) > 0
                )
                
                # Check for iframes
                iframes = driver.find_elements(By.TAG_NAME, "iframe")
                if iframes:
                    self.log_message(f"Tab {thread_id}: Found {len(iframes)} iframes")
                    time.sleep(1)
                
            except Exception as e:
                self.log_message(f"Tab {thread_id}: Page load verification warning: {str(e)[:50]}...", "WARNING")
            
            # Get page info
            title = driver.title
            page_source_length = len(driver.page_source)
            self.log_message(f"Tab {thread_id}: Page loaded - Title: {title}, Content: {page_source_length} bytes")
            
            # Count as successful request
            self.total_requests += 1
            self.batch_requests += 1
            
            # Simulate human behavior if enabled
            if self.settings.get("human_simulation", True):
                self.log_message(f"Tab {thread_id}: Simulating human behavior...")
                self.simulate_human_behavior(driver, is_headless)
            
            self.log_message(f"Tab {thread_id}: Request completed - closing")
            
            # Update statistics
            self.update_stats_display()
            
        except TimeoutException:
            self.log_message(f"Tab {thread_id}: Timeout waiting for full page load ({page_timeout}s)")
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
                    
    def update_stats_display(self):
        """Update statistics in terminal"""
        active_tabs = len(self.active_drivers)
        stats = f"Total Requests: {self.total_requests} | Batch: {self.current_batch} | Batch Requests: {self.batch_requests} | Active Tabs: {active_tabs}"
        print(f"\n=== STATISTICS ===\n{stats}\n==================\n")
        sys.stdout.flush()
    
    def start_traffic(self):
        """Start traffic generation"""
        try:
            # Validate inputs
            if self.concurrent_tabs <= 0:
                self.log_message("Error: concurrent_tabs must be greater than 0")
                return
            
            if len(self.urls) == 0:
                self.log_message("Error: No URLs configured")
                return
                
            # Start traffic generation
            self.is_running = True
            self.total_requests = 0
            self.current_batch = 0
            self.batch_requests = 0
            self.active_drivers = []
            self.active_threads = []
            self.log_message(f"Starting multi-URL traffic generation with {len(self.urls)} URLs")
            
            # Start worker thread
            threading.Thread(
                target=self.run_traffic_generation,
                args=(self.urls, self.concurrent_tabs),
                daemon=True
            ).start()
            
        except Exception as e:
            self.log_message(f"Failed to start: {e}")
            
    def run_traffic_generation(self, urls, concurrent_tabs):
        """Main traffic generation loop"""
        try:
            self.log_message(f"Starting multi-URL traffic generation with {len(urls)} URLs and {concurrent_tabs} concurrent tabs")
            self.log_message("Agent switching will occur every 10 URLs visited (mid-cycle allowed)")
            
            # Initialize current user agent
            current_user_agent = self.get_random_user_agent()
            self.log_message(f"Initial agent: {current_user_agent[:50]}...")
            
            # Calculate cycle information
            total_urls = len(urls)
            urls_per_cycle = total_urls
            batches_per_cycle = (total_urls + concurrent_tabs - 1) // concurrent_tabs
            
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
                    
                    # Check if we need to switch agent (every 10 URLs)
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
                        url_index = ((self.current_batch - 1) * concurrent_tabs + i) % total_urls
                        url = urls[url_index]
                        
                        # Each tab gets its own driver with fresh history when agent switches
                        user_agent_for_this_tab = current_user_agent
                        
                        thread = threading.Thread(
                            target=self.visit_url,
                            args=(url, user_agent_for_this_tab, f"Batch{self.current_batch}-Tab{i+1}", True)  # Always headless
                        )
                        threads.append(thread)
                        self.active_threads.append(thread)
                        thread.start()
                        
                    # Update statistics immediately
                    self.update_stats_display()
                    
                    # Wait for all threads to complete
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
                    
                    # Brief delay between batches
                    delay = self.settings.get("delay_between_batches", 1.0)
                    if self.is_running:
                        time.sleep(delay)
                        
                except Exception as e:
                    self.log_message(f"Batch {self.current_batch} error: {e}")
                    if self.is_running:
                        time.sleep(1)  # Brief pause before retry
                    
            self.log_message(f"Traffic generation stopped - Total: {self.total_requests} requests in {self.current_batch} batches")
                    
        except Exception as e:
            self.log_message(f"Traffic generation error: {e}")
            
    def stop_traffic(self):
        """Stop traffic generation"""
        self.is_running = False
        self.log_message("Stopping traffic generation...")
        
    def force_close_all(self):
        """Force close all Chrome processes"""
        self.is_running = False
        self.log_message("Force closing all browsers...")
        
        # Force close all Chrome processes (Linux only)
        try:
            if sys.platform.startswith('linux'):
                subprocess.run(['pkill', '-f', 'chrome'], capture_output=True)
                subprocess.run(['pkill', '-f', 'chromedriver'], capture_output=True)
                subprocess.run(['killall', 'chrome'], capture_output=True)
                subprocess.run(['killall', 'chromium'], capture_output=True)
                subprocess.run(['killall', 'chromedriver'], capture_output=True)
            
            self.log_message("All Chrome processes terminated")
        except Exception as e:
            self.log_message(f"Error force closing: {e}")

def main():
    """Main execution function"""
    try:
        # Create traffic generator instance
        generator = TrafficGeneratorCLI()
        
        # Start traffic generation automatically
        generator.start_traffic()
        
        # Keep the main thread alive and handle user input
        print("\nTraffic generator is running...")
        print("Press Ctrl+C to stop gracefully")
        print("Type 'stop' and press Enter to stop")
        print("Type 'stats' and press Enter to show statistics")
        print("Type 'force' and press Enter to force close all browsers")
        
        while generator.is_running:
            try:
                # Non-blocking input check
                import select
                import sys
                
                if select.select([sys.stdin], [], [], 0.1)[0]:
                    user_input = sys.stdin.readline().strip().lower()
                    
                    if user_input == 'stop':
                        generator.stop_traffic()
                    elif user_input == 'stats':
                        generator.update_stats_display()
                    elif user_input == 'force':
                        generator.force_close_all()
                        break
                        
            except (ImportError, OSError):
                # Fallback for systems without select
                time.sleep(1)
                
    except KeyboardInterrupt:
        print("\nReceived interrupt signal. Stopping...")
        if 'generator' in locals():
            generator.stop_traffic()
    except Exception as e:
        print(f"Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
