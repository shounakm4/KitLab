// the calendar fills the same date fields that django already validates
const rentalCalendar = document.getElementById("rental-calendar");
if (rentalCalendar) {
  const calendarForm = document.querySelector(".quote-form");
  const rentalStart = document.getElementById("start");
  const rentalEnd = document.getElementById("end");
  let monthRequest = null;

  // redraw the selected range after typing dates or replacing a month
  function showSelection() {
    const selectionMessage = rentalCalendar.querySelector("#calendar-selection");
    const days = rentalCalendar.querySelectorAll(".calendar-day");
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

  // ask django for the next month, then replace only the calendar on this page
  async function changeMonth(link) {
    if (monthRequest) return;
    const controller = new AbortController();
    monthRequest = controller;
    const choices = new URLSearchParams(new FormData(calendarForm));
    const month = link.dataset.month;
    choices.set("calendar_month", month);
    choices.set("browse_calendar", "1");
    rentalCalendar.setAttribute("aria-busy", "true");
    rentalCalendar.querySelector("#calendar-selection").textContent = "Loading month…";
    rentalCalendar.querySelectorAll("a[data-month]").forEach(function (nav) {
      nav.setAttribute("aria-disabled", "true");
    });
    try {
      const response = await fetch(calendarForm.action + "?" + choices.toString(), {
        signal: controller.signal,
        headers: { Accept: "text/html" },
      });
      if (!response.ok) throw new Error("calendar request failed");
      const page = new DOMParser().parseFromString(await response.text(), "text/html");
      const nextCalendar = page.getElementById("rental-calendar");
      const nextMonth = page.querySelector('input[name="calendar_month"]');
      if (!nextCalendar || !nextMonth || nextMonth.value !== month) {
        throw new Error("calendar response was incomplete");
      }
      if (controller.signal.aborted) return;

      // remember the current position, including any scrolling while the month loaded
      const scrollX = window.scrollX;
      const scrollY = window.scrollY;
      const keepFocus = document.activeElement === link;
      const direction = link.dataset.direction;
      rentalCalendar.innerHTML = nextCalendar.innerHTML;
      rentalCalendar.dataset.rangeStart = nextCalendar.dataset.rangeStart;
      calendarForm.querySelector('input[name="calendar_month"]').value = month;
      showSelection();
      if (keepFocus) {
        const nextLink = rentalCalendar.querySelector('a[data-direction="' + direction + '"]') ||
          rentalCalendar.querySelector("a[data-month]");
        if (nextLink) nextLink.focus({ preventScroll: true });
      }
      window.scrollTo(scrollX, scrollY);
    } catch (error) {
      // leave the existing month and choices usable when the connection fails
      if (error.name !== "AbortError") {
        rentalCalendar.querySelector("#calendar-selection").textContent = "Could not load that month. Please try again.";
      }
    } finally {
      if (monthRequest === controller) {
        monthRequest = null;
        rentalCalendar.removeAttribute("aria-busy");
        rentalCalendar.querySelectorAll("a[data-month]").forEach(function (nav) {
          nav.removeAttribute("aria-disabled");
        });
      }
    }
  }

  // one listener also handles the new day buttons and arrows after a month changes
  rentalCalendar.addEventListener("click", function (event) {
    const link = event.target.closest("a[data-month]");
    if (link) {
      event.preventDefault();
      changeMonth(link);
      return;
    }
    const day = event.target.closest(".calendar-day");
    if (!day || day.disabled || monthRequest) return;
    const days = rentalCalendar.querySelectorAll(".calendar-day");
    const selectionMessage = rentalCalendar.querySelector("#calendar-selection");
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
  rentalStart.addEventListener("change", showSelection);
  rentalEnd.addEventListener("change", showSelection);

  // editing a selection makes the old quote stale, so ask for a fresh check
  function invalidateQuote() {
    // do not install a month that was checked against choices the customer just changed
    if (monthRequest) {
      monthRequest.abort();
      rentalCalendar.querySelector("#calendar-selection").textContent = "Your choices changed. Choose the month again.";
    }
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
