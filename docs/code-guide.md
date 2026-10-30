# simple guide to the kitlab code

read the short comments beside the code first. they explain the purpose of a file, function or important rule. python comments start with `#`, javascript comments with `//`, css comments with `/*`, and hidden django template comments with `{#`.

## where to start

| place | what it does |
| --- | --- |
| `kitlab/kitlabproj/manage.py` | runs django commands, such as starting the server or running tests. |
| `kitlab/kitlabproj/kitlabproj/` | holds the project settings and the first list of page addresses. |
| `kitlab/kitlabproj/accounts/` | handles registration, roles, partner review and employee pages. |
| `kitlab/kitlabproj/inventory/` | handles shops, equipment, kit contents, stock checks, collection and returns. |
| `kitlab/kitlabproj/storefront/` | handles customer browsing, quotes, purchases, cancellations, extensions and support. |
| `kitlab/kitlabproj/templates/` | holds the html pages and reusable page sections. |
| `kitlab/kitlabproj/static/` | holds styles and the small browser scripts. |
| `scripts/test_calendar_navigation.cjs` | checks calendar behaviour with a small fake browser; it is only a developer test. |
| `docs/design/` | holds diagrams and the commented scripts that draw them. |

the working application is inside `kitlab/kitlabproj/`. the virtual environment and local database are development files, not code to submit or edit by hand.

## how a normal page works

1. `urls.py` matches an address to a view function.
2. `views.py` checks access and chooses the page or action.
3. `forms.py` checks typed values and turns valid text into dates, numbers or allowed choices.
4. a service function applies the business rules, such as checking stock or a cancellation deadline.
5. `models.py` describes the database records and their relationships.
6. a template displays the result. template variables show server values; loops repeat items; conditions decide which section appears.

opening a page normally uses a get request. saving a purchase, cancellation or support issue requires a post request. the csrf token helps prevent another website from submitting that action using the customers session. after a successful post, a redirect opens the saved result, so refreshing the page does not repeat the form submission.

## database words in plain language

- a model describes one kind of saved record, such as a shop or booking.
- a foreign key links a record to another record, such as an equipment unit to its shop.
- a queryset describes which rows to read or change. ownership filters keep a customer or partner inside their own records.
- `clean` checks whether values make sense. `full_clean` also runs the model field and constraint checks.
- a constraint is a database rule, such as preventing the same request from being saved twice.
- a migration is a saved step that changes the database structure. the comments explain its purpose; the generated operations describe the actual change.
- a transaction groups writes so they all succeed or all roll back. the existing sqlite immediate transaction takes its write reservation before checking stock.

## what happens when a customer books

the form checks dates and allowed extras. the quote uses database prices and checks the combined equipment quantities. a quote reads records; it does not reserve anything.

the signed review keeps the accepted terms together and lets the server detect altered data. confirmation checks those terms and current stock again, then saves the purchase, exact unit reservations, accepted price lines, simulated payment and history event together. a request key identifies a repeated attempt so it cannot charge twice.

cancellation checks ownership, status and the singapore cutoff again before recording a full simulated refund. an extension keeps the same units and original daily rate, and records an additional payment. support cases are separate: opening or resolving a case does not change rental stock or money.

## why changing the month no longer reloads the page

the month arrow asks django for the chosen month using `fetch`. django still calculates the day availability. the browser reads the returned html and replaces only the calendar section.

the date fields, extra checkboxes and existing quote stay on the same page. the script remembers the current scroll position and restores it after replacing the month. one click listener on the calendar also handles its new buttons, so they keep working after replacement.

only one month request runs at a time. editing the dates or extras cancels a request based on the old choices. a failed or incomplete response leaves the old month usable and shows a retry message. a keyboard user keeps focus on a usable month arrow. the normal month links remain a fallback when javascript is unavailable.

## reading the tests

test setup builds fictional records. each `test_` function checks one expected result or refused action. assertions say what must be true. mocked clocks let tests check exact deadlines. separate database connections check competing requests. injected errors prove that a failed transaction leaves no partial save.

the calendar test uses fake controls and a fake request to check browser logic without another installed package. run it with `node --test scripts/test_calendar_navigation.cjs`. node is not needed to run the django application.

for code review, trace one input through the form, service, saved records and displayed result. explain the ownership check, price source, stock rule and repeat-request protection at the point where each is used. the trained recommendation model and completion earnings remain separate team integrations; comments do not mean those unfinished operations exist.
