===============================================================================
KITLAB - EVENT EQUIPMENT RENTAL PLATFORM
IS2108 | AY2026/27 Semester 1 | Updated: 14 November 2026
===============================================================================

DEMONSTRATION VIDEO
https://youtu.be/sKMeRmr9YQs

CONTENTS
  1. Group details                     6. Walkthrough and machine learning
  2. Project overview                  7. Optional shared demonstration
  3. Before you start                  8. Checks and troubleshooting
  4. Install and run                   9. File guide and submission notes
  5. Demo accounts and navigation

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

Technology: Python 3.14.7, Django 5.2, SQLite, Django templates and plain CSS,
with limited JavaScript. No separate database server or payment account is needed.

-------------------------------------------------------------------------------
3. BEFORE YOU START
-------------------------------------------------------------------------------

Install Python 3.14.7 and extract the project before running commands. The supplied
ML artifact checks the exact Python and dependency versions recorded with it.
Internet access is needed to install the packages in requirements.txt.

All commands below start from the PROJECT ROOT: the folder containing README.md
and kitlab/, ml/, data/ and scripts/. This readme.txt is inside kitlab/, one level
below that root. Open your terminal at the project root.

Keep these folders together. kitlab/requirements.txt includes ../ml/requirements.txt,
and Django loads the supplied model from the adjacent ml/ folder. Copying only
kitlab/ leaves the ML dependencies and artifact missing.

-------------------------------------------------------------------------------
4. INSTALL AND RUN
-------------------------------------------------------------------------------

A. Create and activate a virtual environment.

   macOS / Linux:
     python3.14 --version
     python3.14 -m venv kitlab/venv
     source kitlab/venv/bin/activate

   Windows PowerShell:
     py -3.14 --version
     py -3.14 -m venv kitlab/venv
     .\kitlab\venv\Scripts\Activate.ps1

   Confirm the displayed version is 3.14.7. With the environment active, the
   following commands work on both systems. Stay in the project root.

B. Install dependencies and initialise the local database.

     python -m pip install -r kitlab/requirements.txt
     python kitlab/kitlabproj/manage.py check
     python kitlab/kitlabproj/manage.py migrate

C. Prepare the fictional catalogue, logins and ML demonstration histories.

     python kitlab/kitlabproj/manage.py load_demo_data
     python kitlab/kitlabproj/manage.py setup_demo_accounts
     python kitlab/kitlabproj/manage.py load_recommendation_demo

   Run these in order. The catalogue loader alone does not set login passwords.
   The recommendation loader creates fictional Completed rentals and verifies
   actual saved-model ranking. It does not retrain the model. Existing demo
   records are checked or retained; the named demo accounts receive the demo
   password in section 5.

D. Start the website.

     python kitlab/kitlabproj/manage.py runserver

   Open http://127.0.0.1:8000/ in your browser. Keep the terminal open while using
   the website. Press Ctrl-C in that terminal to stop the server.

For later sessions, activate the environment and run Step D again. The SQLite
database retains your changes. Run migrate again after pulling new migrations.
Run deactivate when you want to leave the virtual environment.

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
Future bookings cannot be collected immediately; section 7 provides prepared
examples for demonstrating the full rental lifecycle.

A cancellation request alone leaves the booking and stock reservation unchanged.
The owning partner must approve the eligible full refund, then resolve the support
case with its outcome. A support reply alone does not move stock or money.

The trusted joblib model is supplied in ml/artifacts/ml01-v1/. Training CSVs in
data/raw/ml01-v1/ stay offline and are not automatically imported into the website.
Setup does not require training a replacement model.

-------------------------------------------------------------------------------
7. OPTIONAL SHARED DEMONSTRATION
-------------------------------------------------------------------------------

For prepared examples across all three roles using a shared disposable database,
run from the project root with the virtual environment active:

  python scripts/team_demo.py

  Customer: http://127.0.0.1:8012/           (customer_demo1)
  Partner:  http://127.0.0.1:8015/partner/   (partner_demo1 or partner_demo3)
  Employee: http://127.0.0.1:8018/employee/  (employee_demo1)

All passwords are password. These servers share the prepared database and use
separate login cookies, so all roles can stay signed in in the same browser.
Refresh after another role changes a record. The terminal prints current dates,
booking references, routes and the temporary database location. These localhost
URLs work on the computer running the servers.

The launcher leaves the normal working database untouched. Stop all three servers
with Ctrl-C; rerun for fresh examples. Follow docs/demo-guide.md and
docs/team-presentation-script.md for the prepared run order and optional staged
clock. This is an alternative to the normal server, not a required setup step.

-------------------------------------------------------------------------------
8. CHECKS AND TROUBLESHOOTING
-------------------------------------------------------------------------------

Run from the project root with the virtual environment active:

  python -m pip check
  python kitlab/kitlabproj/manage.py check
  python kitlab/kitlabproj/manage.py migrate --check
  python ml/verify_artifact.py

To run the automated application tests:

  python kitlab/kitlabproj/manage.py test accounts inventory storefront --settings=kitlabproj.test_settings --noinput

Common issues:

  Missing Django / missing package
    Activate the environment, then repeat the dependency installation.

  Cannot find manage.py or requirements.txt
    Start commands at the root containing kitlab/, ml/, data/ and scripts/.

  "no such table" or unapplied migrations
    Stop the server, run migrate as shown in section 4, then restart it.

  Empty catalogue or demo sign-in fails
    Run load_demo_data, then setup_demo_accounts. For trained recommendation
    examples, also run load_recommendation_demo. Check the username and role.

  Recommendation loader reports fallback / model verification fails
    Confirm Python 3.14.7, install pinned requirements and keep ml/ beside kitlab/.
    Run ml/verify_artifact.py and inspect the output before retrying. Website
    fallback suggestions do not verify that the trained model loaded successfully.

  Port 8000 is already in use
    Stop the other server, or run:
      python kitlab/kitlabproj/manage.py runserver 8001
    Then open http://127.0.0.1:8001/. The shared demo needs ports 8012, 8015 and
    8018 available.

  PowerShell blocks environment activation
    Activation is optional. Replace python in subsequent commands with
    .\kitlab\venv\Scripts\python.exe to use the environment directly.

-------------------------------------------------------------------------------
9. FILE GUIDE AND SUBMISSION NOTES
-------------------------------------------------------------------------------

  README.md                      Repository overview and development guide
  kitlab/readme.txt               This setup and demonstration guide
  kitlab/requirements.txt         Application dependencies, including ML pins
  kitlab/kitlabproj/manage.py     Django management entry point
  kitlab/kitlabproj/accounts/     Authentication and employee workflows
  kitlab/kitlabproj/inventory/    Partner catalogue, stock and rental operations
  kitlab/kitlabproj/storefront/   Customer bookings, support and recommendations
  ml/                            Model scripts, dependency pins and saved artifact
  data/                          Fictional catalogue and offline ML data
  scripts/team_demo.py           Shared disposable demonstration launcher
  docs/demo-guide.md             Detailed demonstration instructions
  docs/testing.md                Additional verification commands
  docs/code-guide.md             Code navigation and workflow traces

Section 1 contains personal details for the private coursework submission. Keep
these out of public Git history. Include this guide and requirements with the source;
retain relative paths between kitlab/, ml/, data/ and scripts/. Exclude .git,
virtual environments, caches and local working databases. After arranging the
final docs/source submission archive, extract it and follow section 4 again to
confirm it runs independently of your development folder.
