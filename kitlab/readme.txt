===============================================================================
KITLAB - EVENT EQUIPMENT RENTAL PLATFORM
IS2108 | AY2026/27 Semester 1 | Updated: 14 November 2026
===============================================================================

DEMONSTRATION VIDEO
https://youtu.be/sKMeRmr9YQs

CONTENTS
  1. Group details                     5. Demo accounts and navigation
  2. Project overview                  6. Walkthrough and machine learning
  3. Before you start                  7. Checks and troubleshooting
  4. Install and run                   8. File guide

-------------------------------------------------------------------------------
1. GROUP DETAILS
-------------------------------------------------------------------------------

Group number: PP01
Group leader: Mirji Shounak Dhananjay

Member 1 (Group leader)
  Full name:      Mirji Shounak Dhananjay
  Student number: A0320783E
  Email:          e1523690@u.nus.edu
  Contact number: 87192149

Member 2
  Full name:      Danial-Zanefy Bin Azman
  Student number: A0323067J
  Email:          e1525974@u.nus.edu
  Contact number: 90603619

Member 3
  Full name:      Devireddy Poorvek Reddy
  Student number: A0320643N
  Email:          e1523550@u.nus.edu
  Contact number: 88661274

-------------------------------------------------------------------------------
2. PROJECT OVERVIEW
-------------------------------------------------------------------------------

KitLab lets customers rent event kits and optional equipment extras from partner
shops. Customers browse availability, review prices, book rentals, extend collected
rentals and request support or refunds. Partners manage their own catalogue,
equipment, packing, collection, returns, maintenance and earnings. Platform
employees review partner applications, moderate listings and oversee bookings
and financial records through a custom employee workspace.

A saved machine-learning classifier ranks optional add-ons for eligible returning
customers. New customers and unavailable-model cases use fallback suggestions.
All payments, refunds, earnings and prepared rental histories are simulated.

Technology: Python 3.12 or newer (tested on 3.14.7), Django 5.2, SQLite, Django
templates and plain CSS, with limited JavaScript. No separate database server or
payment account is needed.

-------------------------------------------------------------------------------
3. BEFORE YOU START
-------------------------------------------------------------------------------

Install Python 3.12 or newer (developed and tested on 3.14.7; also tested on 3.13).
Internet access is needed to install the packages in requirements.txt.

All commands below run from THIS folder: the one containing readme.txt,
requirements.txt and kitlabproj/. Open your terminal here before starting.

The trained model is bundled inside kitlabproj/ml_artifacts/, so nothing outside
this folder is needed. requirements.txt pins scikit-learn to the version used for
training; keep that pin, because an older scikit-learn cannot read the saved model.

-------------------------------------------------------------------------------
4. INSTALL AND RUN
-------------------------------------------------------------------------------

A. Create and activate a virtual environment.

   macOS / Linux:
     python3 --version
     python3 -m venv venv
     source venv/bin/activate

   Windows PowerShell:
     py --version
     py -m venv venv
     .\venv\Scripts\Activate.ps1

   Confirm the displayed version is 3.12 or newer. With the environment active,
   the following commands work on both systems.

B. Install dependencies and initialise the local database.

     python -m pip install -r requirements.txt
     python kitlabproj/manage.py check
     python kitlabproj/manage.py migrate

C. Prepare the fictional catalogue, logins and ML demonstration histories.

     python kitlabproj/manage.py load_demo_data
     python kitlabproj/manage.py setup_demo_accounts
     python kitlabproj/manage.py load_recommendation_demo

   Run these in order. The catalogue loader alone does not set login passwords.
   The recommendation loader creates fictional Completed rentals and checks that
   the saved model ranks them (it prints source=ranker with example kit URLs).
   It does not retrain the model.

   Optional: python kitlabproj/manage.py load_business_catalogue
   adds 30 further fictional shops and their kits to the catalogue.

D. Start the website.

     python kitlabproj/manage.py runserver

   Open http://127.0.0.1:8000/ in your browser. Keep the terminal open while using
   the website. Press Ctrl-C in that terminal to stop the server.

For later sessions, activate the environment and run Step D again. The SQLite
database retains your changes. Run deactivate to leave the virtual environment.

-------------------------------------------------------------------------------
5. DEMO ACCOUNTS AND NAVIGATION
-------------------------------------------------------------------------------

All eight fictional demo accounts use this password: password

  Username                         Role / prepared example
  -------------------------------  --------------------------------------------
  customer_demo1                   Customer with lighting-focused history
  customer_demo2                   Customer with audio-focused history
  customer_demo3                   New customer; fallback recommendations
  partner_demo1                    Bright Events shop partner
  partner_demo2                    Party Pals shop partner
  partner_demo3                    SoundSpace shop partner
  employee_demo1                   Platform employee
  employee_demo2                   Platform employee

Main pages (with the normal server running):

  Storefront:         http://127.0.0.1:8000/
  Sign in:            http://127.0.0.1:8000/accounts/login/
  Account workspace:  http://127.0.0.1:8000/accounts/
  Partner portal:     http://127.0.0.1:8000/partner/
  Employee workspace: http://127.0.0.1:8000/employee/

Use an account matching the workspace you want to explore. Customers can also
register through the website; public registration does not grant employee access.
Use the custom /employee/ workspace for the project's employee workflows.

Sign out before changing roles on the normal server, or use separate browser
profiles to keep roles signed in independently.

-------------------------------------------------------------------------------
6. WALKTHROUGH AND MACHINE LEARNING
-------------------------------------------------------------------------------

1) Customer: Sign in as customer_demo1. Browse kits, select available dates, review
   Recommended Add-ons, update the quote and confirm a booking. Open your bookings
   to inspect its details, request support or request cancellation and a refund.

2) Partner: Sign in as the owner of the booked kit's shop. Explore catalogue and
   stock management, booking preparation, collection and returns. Inspect the
   entire returned kit, then explicitly complete the rental to record earnings.
   The owning partner handles booking support and approves eligible refunds.

3) Employee: Sign in as employee_demo1. Explore partner application review, listing
   moderation, booking oversight and finance. Employees inspect financial outcomes;
   support resolution and refund approval belong to shop partners.

4) ML comparison: Use customer_demo1 and customer_demo2 on the same Presentation
   Kit and available dates to compare personalised suggestions. The history loader
   prints verified kit URLs and dates. Use customer_demo3 to see the new-customer
   fallback. Only earlier Completed choices contribute to customer history.
   Extras remain optional and stock is rechecked before booking.

Rental timing uses Singapore time. New bookings start tomorrow or later.
Collection opens at 09:00 on the start date; return is due at 18:00 on the end date.
Extensions must be requested strictly before 17:00 on the current end date.
Future bookings cannot be collected immediately, so a booking made today can only
be collected from its start date onwards.

A cancellation request alone leaves the booking and stock reservation unchanged.
The owning partner must approve the eligible full refund, then resolve the support
case with its outcome. A support reply alone does not move stock or money.

The trained joblib model is supplied in kitlabproj/ml_artifacts/ml01-v1/ and is
loaded by Django; setup does not retrain it. On first use the app checks the file's
hash and confirms the model reproduces the scores saved at training time. If that
check fails, the site keeps working with popularity-based suggestions and the
server terminal prints the reason.

-------------------------------------------------------------------------------
7. CHECKS AND TROUBLESHOOTING
-------------------------------------------------------------------------------

Run from this folder with the virtual environment active:

  python -m pip check
  python kitlabproj/manage.py check
  python kitlabproj/manage.py migrate --check

To run the automated application tests:

  python kitlabproj/manage.py test accounts inventory storefront --settings=kitlabproj.test_settings --noinput

Common issues:

  Missing Django / missing package
    Activate the environment, then repeat the dependency installation.

  Cannot find manage.py or requirements.txt
    Open the terminal in the folder containing readme.txt and kitlabproj/.

  "no such table" or unapplied migrations
    Stop the server, run migrate as shown in section 4, then restart it.

  Empty catalogue or demo sign-in fails
    Run load_demo_data, then setup_demo_accounts. For trained recommendation
    examples, also run load_recommendation_demo. Check the username and role.

  Recommendations show "popular" suggestions only / loader reports fallback
    Check that Python is 3.12 or newer and that requirements.txt installed without
    errors (scikit-learn 1.9.1). The server terminal prints why the model could
    not be used.

  Port 8000 is already in use
    Stop the other server, or run:
      python kitlabproj/manage.py runserver 8001
    Then open http://127.0.0.1:8001/.

  PowerShell blocks environment activation
    Activation is optional. Replace python in subsequent commands with
    .\venv\Scripts\python.exe to use the environment directly.

-------------------------------------------------------------------------------
8. FILE GUIDE
-------------------------------------------------------------------------------

  readme.txt                          This setup and demonstration guide
  requirements.txt                    Application and model dependencies
  kitlabproj/manage.py                Django management entry point
  kitlabproj/kitlabproj/              Project settings and URL routing
  kitlabproj/accounts/                Registration, sign-in and employee workflows
  kitlabproj/inventory/               Partner catalogue, stock and rental operations
  kitlabproj/storefront/              Customer bookings, support and recommendations
  kitlabproj/templates/, static/      Page templates, CSS and minimal JavaScript
  kitlabproj/ml_artifacts/ml01-v1/    Saved joblib model, metadata and evaluation
  kitlabproj/demo_data/catalogue/     Fictional catalogue tables for the optional loader
