// the calendar fills the same date fields that django already validates
const rentalCalendar = document.getElementById("rental-calendar");
if (rentalCalendar) {
  const calendarForm = document.querySelector(".quote-form");
  const rentalStart = document.getElementById("start");
  const rentalEnd = document.getElementById("end");
  const selectionMessage = document.getElementById("calendar-selection");
  const days = rentalCalendar.querySelectorAll(".calendar-day");

  function showSelection() {
    days.forEach(function (day) {
      const selected = day.dataset.available === "true" && rentalStart.value &&
        day.dataset.date >= rentalStart.value && day.dataset.date <= (rentalEnd.value || rentalStart.value);
      day.classList.toggle("calendar-day-selected", Boolean(selected));
      day.setAttribute("aria-pressed", selected ? "true" : "false");
    });
    if (rentalStart.value && rentalEnd.value) {
      selectionMessage.textContent = "Selected: " + rentalStart.value + " to " + rentalEnd.value + ". Check availability for your quote.";
    } else if (rentalStart.value) {
      selectionMessage.textContent = "Start: " + rentalStart.value + ". Now choose your end day.";
    } else {
      selectionMessage.textContent = "Choose a start day, then an end day.";
    }
  }

  days.forEach(function (day) {
    day.addEventListener("click", function () {
      const chosen = day.dataset.date;
      // clicking a highlighted day clears the range so the customer can start again
      if (rentalStart.value && chosen >= rentalStart.value &&
          chosen <= (rentalEnd.value || rentalStart.value)) {
        rentalStart.value = "";
        rentalEnd.value = "";
      } else if (!rentalStart.value ||
                 (rentalEnd.value && rentalEnd.value !== rentalStart.value) ||
                 chosen < rentalStart.value) {
        // one click selects a one-day rental, a later day can extend it into a range
        rentalStart.value = chosen;
        rentalEnd.value = chosen;
      } else {
        let blockedReason = "";
        // check the visible days so a range cannot jump over a red day
        days.forEach(function (between) {
          if (between.dataset.date >= rentalStart.value && between.dataset.date <= chosen &&
              between.dataset.available !== "true") {
            blockedReason = "Your rental would cross an unavailable day. Choose a different range.";
          }
        });
        // django also checked the gap when the start was chosen in another month
        if (rentalStart.value === rentalCalendar.dataset.rangeStart && day.dataset.rangeReason) {
          blockedReason = day.dataset.rangeReason;
        }
        if (blockedReason) {
          selectionMessage.textContent = blockedReason;
          return;
        }
        rentalEnd.value = chosen;
      }
      rentalStart.dispatchEvent(new Event("change", { bubbles: true }));
      showSelection();
    });
  });

  rentalStart.addEventListener("change", showSelection);
  rentalEnd.addEventListener("change", showSelection);

  rentalCalendar.querySelectorAll("a[data-month]").forEach(function (link) {
    link.addEventListener("click", function (event) {
      event.preventDefault();
      // carry unsent dates and extras into the next month without showing form errors
      const choices = new URLSearchParams(new FormData(calendarForm));
      choices.set("calendar_month", link.dataset.month);
      choices.set("browse_calendar", "1");
      window.location.assign(calendarForm.action + "?" + choices.toString());
    });
  });

  // editing a selection makes the old quote stale, so ask for a fresh check
  function invalidateQuote() {
    const oldQuote = document.querySelector(".quote-result");
    const oldNotification = document.getElementById("availability-notification");
    if (oldQuote) oldQuote.hidden = true;
    if (oldNotification) oldNotification.hidden = true;
    // old suggestions were checked against the previous dates and extras
    const suggestions = document.getElementById("addon-suggestions");
    const refreshMessage = document.getElementById("suggestions-stale");
    if (suggestions) suggestions.hidden = true;
    if (refreshMessage) refreshMessage.hidden = false;
  }
  calendarForm.addEventListener("input", invalidateQuote);
  calendarForm.addEventListener("change", invalidateQuote);
  showSelection();
}
