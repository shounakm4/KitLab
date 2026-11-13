# KitLab three person recording script

Target 13 minutes, with two minutes of buffer under the 15 minute limit. Danial
presents the customer, Shounak the partner and Poorvek the employee. Record each
confirmation and its resulting status. Cut long typing, loading and repeated
sign-ins. All financial records are local application records; no bank gateway is
connected.

## Setup and shared data

Run `kitlab/venv/bin/python scripts/team_demo.py` from the repository root. The
three servers share one disposable database and isolate browser cookies by port.
Refresh the other presenter's page after saving an action. The normal working
database is untouched. A new launcher run prepares fictional histories and examples;
it does not reproduce a manually cleared recording database.

Customer uses port 8012, partner port 8015 and employee port 8018. Eight prepared
accounts use password `password`: customer_demo1 to customer_demo3,
partner_demo1 to partner_demo3, and employee_demo1 to employee_demo2. A manually
registered customer retains its own password. Bright Events belongs to
partner_demo1 and SoundSpace belongs to partner_demo3.

Use one main rental for collection, extension, support, return and completion.
Use a separate future rental for the refund. Record both new references. Read
actual prices from the screen; do not reuse an earlier take's figures.

The default clock is the actual Singapore date and time. Bookings start tomorrow
or later. For a rehearsal clock, the generated database folder may contain
`demo-runtime.json` with `{"clock_start":"2026-11-12T10:00:00+08:00"}`. The clock
advances from that file's modification time. Restart all three role servers after
changing it. Remove `clock_start` and restart to return to real time. Keep clock
configuration and manifests local. Label any accelerated recording as a staged
rehearsal; it does not show elapsed real-world rental days.

## Recording order

1. **Customer booking 1 minute 45 seconds**
   Sign in, filter Browse Kits, open a kit, choose dates and extras, Check
   availability, Review quote, accept terms and Confirm booking. Show its reference.
   Say: “Customers select a kit, rental dates and optional extras. I review the
   full price and terms before confirming. This saves the accepted rental and
   reserves physical equipment.”

2. **Partner collection 50 seconds**
   During the valid collection window, open the same reference from Bookings and
   packing lists. Show the customer username and exact units. Confirm handover and
   Record collection. Say: “The owning shop receives the booking. Its packing
   list identifies the equipment to hand over. Collection records the handover.”

3. **Customer extension 50 seconds**
   Open Extend rental, enter a later return date, Check extra days, accept the
   charge and Confirm extension. Show the updated date and total.
   Say: “An extension keeps the same units and accepted daily rates. Availability
   is checked before I confirm the extra charge.”

4. **Customer support request 30 seconds**
   Get booking support, submit “Return location” and ask where to return the kit.
   Show Open. Say: “My question goes directly to the shop responsible for my rental.”

5. **Partner support response 55 seconds**
   Owning partner opens Partner portal, Booking support and the new request.
   Enter the return instructions and Send response and resolve. Refresh as customer.
   Say: “Partners can resolve support only for their own shop. The customer sees
   the recorded reply and Resolved status.”

6. **Separate customer booking and refund request 1 minute 10 seconds**
   Make a future SoundSpace booking, then Request cancellation and refund.
   Submit the refund request and show Open. Say: “This separate future booking
   demonstrates cancellation. The request awaits partner approval; the booking
   and payment remain unchanged until approval.”

7. **SoundSpace partner refund approval 1 minute**
   Sign in as partner_demo3, open Booking support and the refund request.
   Review cancellation and full refund, enter a reason, confirm cancellation and
   show the refund. Return to the case and Send response and resolve.
   Say: “Only this shop's partner can approve the refund. Approval records one full
   refund, cancels the uncollected booking and releases its reservation.”

8. **Customer refund verification 25 seconds**
   Refresh the separate booking and show Cancelled, the original payment, refund
   and partner reply. Say: “The original payment remains visible alongside its
   full refund, preserving the transaction history.”

9. **Main rental return and damage validation 1 minute 15 seconds**
   Return to the main shop and main booking. Show the extended end date, then
   Return entire kit. Mark each unit Good except one Damaged microphone. Submit
   without a note to show validation, add a damage note and Record whole-kit return.
   Say: “The entire kit is inspected together. Damage requires an explanation and
   moves equipment to Maintenance. The rental still awaits completion.”

10. **Completion and earnings 50 seconds**
    Confirm Complete rental, then show its exact earning row.
    Say: “Completion is separate from inspection. The accepted charges determine
    the gross amount, commission and partner share.” Read the actual amounts.

11. **Equipment repair 40 seconds**
    Maintenance and repair, Repair, describe the work and Record condition change.
    Show Active and the history. Say: “The repair restores this equipment to
    Active while retaining its condition history.”

12. **Employee partner approval 1 minute**
    Review partner applications, open a Pending application, approve with a reason
    and Record decision. Show decision history.
    Say: “Employees review partner applications and record a reason, actor and
    timestamp for each decision.” Prepare a Pending applicant before recording.

13. **Employee listing moderation 55 seconds**
    Hide a spare listing with a reason, show its storefront absence, then restore.
    Say: “Employees moderate discovery and new bookings while existing rentals
    keep their accepted terms. I am restoring the listing now.”

14. **Employee financial oversight and closing 55 seconds**
    Show the main rental's initial payment, extension and completed earning, then
    the separate booking's payment and refund. Say: “Employees oversee financial
    records. Partners handle customer support and refund approvals. This completes
    our customer, partner and employee workflows. Thank you.”

Optional suggestions can appear while browsing in clip 1. A fresh customer receives
fallback suggestions. To claim trained personalisation, prepare and verify returning
customers' Completed histories first. Clearing rental histories removes that evidence.
