import time

from selenium import webdriver
import os
from dotenv import load_dotenv
from selenium.common import NoSuchElementException, TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support.wait import WebDriverWait
from selenium.webdriver.support import expected_conditions as ec

# ----------------  Step 1 - Setup, Chrome Profile and Basic Navigation ----------------

load_dotenv()
account_email = os.getenv("ACCOUNT_EMAIL")
account_password = os.getenv("ACCOUNT_PASSWORD")
gym_url = "https://appbrewery.github.io/gym/"

#Configure Selenium to stay open using the Chrome option:
chrome_options = webdriver.ChromeOptions()
chrome_options.add_experimental_option("detach", True)

#Give Selenium it's own user profile.
user_data_dir = os.path.join(os.getcwd(), "chrome_profile")

#Tell your Chrome Driver to use the directory you specified to store a "profile"
chrome_options.add_argument(f"--user-data-dir={user_data_dir}")

#Run Selenium and have it navigate to the gym website:
driver = webdriver.Chrome(options=chrome_options)
driver.get(gym_url)

# Alternative to using time.sleep(): use a standalone wait object
wait = WebDriverWait(driver, 2)

#Simple retry wrapper
def retry(func, retries=7, description=None):
    for i in range(retries):
        print(f"Trying {description}. Attempt: {i+1}")
        try:
            return func()
        except TimeoutException:
            if i == retries - 1:
                raise
            time.sleep(1)

# Function to perform entire login process with retry

def login():

    #Click on the login button
    login_button = wait.until(ec.element_to_be_clickable((By.ID, "login-button")))
    login_button.click()

    #provide email address and password as input
    email_input = wait.until(ec.presence_of_element_located((By.ID, "email-input")))
    email_input.clear()
    email_input.send_keys(account_email)
    password_input = driver.find_element(By.ID, "password-input")
    password_input.clear()
    password_input.send_keys(account_password)

    #click on login submit button
    login_submit_button = driver.find_element(By.ID, "submit-button")
    login_submit_button.click()

    #wait for schedule page to load
    wait.until(ec.presence_of_element_located((By.ID, "schedule-page")))

# Getting a SessionNotCreatedException?
# Remember to *Quit* Selenium's Chrome Instance before trying to click "run"

# Function to book a class process that checks if the button text changed with retry
def book_class(booking_button):
    booking_button.click()
    # Wait for button state to change - will time out if booking failed
    wait.until(lambda d: booking_button.text == "Booked" or booking_button.text == "Waitlisted")

# Put the entire login flow into the retry-wrapper
retry(login, description="login")

#find all class cards
class_cards = driver.find_elements(By.CSS_SELECTOR, "div[id^='class-card-']")

# Counters for booked classes for the booking summary
booked_count = 0
waitlist_count = 0
already_booked_count = 0

processed_classes = []

for card in class_cards:
    #get the day title from the parent day group
    day_group = card.find_element(By.XPATH, "./ancestor::div[contains(@id,'day-group-')]")
    day_title = day_group.find_element(By.TAG_NAME,"h2").text
    # Check if this is a Tuesday or Thursday
    if "Tue" in day_title or "Thu" in day_title:
        #Check if this is a 6 pm class
        time_text = card.find_element(By.CSS_SELECTOR,"p[id^='class-time-']").text
        if "6:00 PM" in time_text:
            #get the class name
            class_name = card.find_element(By.CSS_SELECTOR,"h3[id^='class-name-']").text

            #find and click the book button
            button = card.find_element(By.CSS_SELECTOR,"button[id^='book-button-']")

            class_info = f"{class_name} on {day_title}"

            #check if already booked
            if button.text == "Booked":
                print(f"👍 Already Booked: {class_name} on {day_title}")
                already_booked_count += 1
                #Add detailed class info
                processed_classes.append(f"[Booked] {class_info}")
            elif button.text == "Waitlisted":
                print(f"👍 Already on waitlist: {class_name} on {day_title}")
                already_booked_count += 1
                #Add detailed class info
                processed_classes.append(f"[Waitlisted] {class_info}")
            elif button.text == "Book Class":
                #Book the class
                retry(lambda: book_class(button), description="Booking")
                print(f"👍 Successfully booked: {class_name} on {day_title}")
                booked_count += 1
                # Add detailed class info
                processed_classes.append(f"[New Booking] {class_info}")
                # Wait a moment for the button state to update
                time.sleep(0.5)
            elif button.text == "Join Waitlist":
                #join waitlist if class is full
                button.click()
                print(f"👍 joined waitlist for: {class_name} on {day_title}")
                waitlist_count += 1
                # Add detailed class info
                processed_classes.append(f"[New Waitlist] {class_info}")
                time.sleep(0.5)

# Print summary
# print("\n--- BOOKING SUMMARY ---")
# print(f"Classes booked: {booked_count}")
# print(f"Waitlists joined: {waitlist_count}")
# print(f"Already booked/waitlisted: {already_booked_count}")
# print(f"Total Tuesday 6pm classes processed: {booked_count + waitlist_count + already_booked_count}")
#
# #print detailed class list
# print("\n---DETAILED CLASS LIST---")
# for class_detail in processed_classes:
#     print(f"  • {class_detail}")

# ----------------  Verify Class Bookings on My Bookings Page ----------------

total_booked = booked_count + already_booked_count + waitlist_count
print(f"\n--- Total Tuesday/Thursday 6pm classes: {total_booked} ---")
print("\n--- VERIFYING ON MY BOOKINGS PAGE ---")

# Function to navigate to my bookings with retry
def get_my_bookings():

    # navigate to My Bookings Page
    my_bookings_link = wait.until(ec.element_to_be_clickable((By.ID,"my-bookings-link")))
    my_bookings_link.click()

    #wait for My Bookings page to load - will time out if navigation failed
    wait.until(ec.presence_of_element_located((By.ID, "my-bookings-page")))

    # Find ALL booking cards (both confirmed and waitlist)
    cards = driver.find_elements(By.CSS_SELECTOR, "div[id*='card-']")
    # Ensure we actually found cards - if empty, the page might not have loaded
    if not cards:
        raise TimeoutException("No booking cards found - page may not have loaded")
    return cards

# Put navigation to the Bookings page and get cards in the retry wrapper

all_cards = retry(get_my_bookings, description="Get my bookings")

verified_count = 0

for card in all_cards:
    try:
        when_paragraph = card.find_element(By.XPATH, ".//p[strong[text()='When:']]")
        when_text = when_paragraph.text

        # Check if it's a Tuesday or Thursday 6pm class
        if ("Tue" in when_text or "Thu" in when_text) and "6:00 PM" in when_text:
            class_name = card.find_element(By.TAG_NAME,"h3").text
            print(f"  ✔ Verified: {class_name}")
            verified_count += 1

    except NoSuchElementException:
        # Skip if no "When:" text found (not a booking card)
        pass

# Simple comparison
print(f"\n--- VERIFICATION RESULT ---")
print(f"Expected: {total_booked} bookings")
print(f"Found: {verified_count} bookings")

if total_booked == verified_count:
    print("✅ SUCCESS: All bookings verified!")
else:
    print(f"❌ MISMATCH: Missing {total_booked - verified_count} bookings")

