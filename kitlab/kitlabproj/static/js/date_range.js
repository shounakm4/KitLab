// this file stops the customer picking an end date before the start date
// django still checks the dates even when javascript is turned off

// the two date fields on the page
const startInput = document.getElementById("start");
const endInput = document.getElementById("end");

// today as yyyy-mm-dd, which is the format a date field understands
// we build it from the local date because toisostring uses utc and can be a day off
function todayString() {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return now.getFullYear() + "-" + month + "-" + day;
}

// the quote form gets its earliest date from django in singapore time
// the catalogue still uses today's date until its date filter is connected
const earliestStart = startInput ? startInput.min || todayString() : todayString();

function updateLimits(clearInvalidEnd) {
  startInput.min = earliestStart;

  // the end date can not be before the start date, or before today if no start is picked yet
  endInput.min = startInput.value > earliestStart ? startInput.value : earliestStart;

  // if an end date was already chosen and is now too early, clear it so the customer picks again
  if (clearInvalidEnd && endInput.value && endInput.value < endInput.min) {
    endInput.value = "";
  }
}

// only run if the page has both date fields
if (startInput && endInput) {
  // run once when the page loads, then again every time the start date changes
  // keep submitted values on page load so the customer can see and fix any errors
  updateLimits(false);
  startInput.addEventListener("change", function () {
    updateLimits(true);
  });
}

// let the customer close the message after reading the availability result
const availabilityNotification = document.getElementById("availability-notification");
const dismissAvailability = document.getElementById("dismiss-availability");
if (availabilityNotification && dismissAvailability) {
  // leave the result visible for four seconds, then fade it out over one second
  setTimeout(function () {
    availabilityNotification.classList.add("is-fading");
    setTimeout(function () {
      availabilityNotification.hidden = true;
      // keep keyboard focus on the page if the close button was being used
      if (document.activeElement === dismissAvailability) {
        document.querySelector(".quote-form button[type='submit']").focus();
      }
    }, 1000);
  }, 4000);

  dismissAvailability.addEventListener("click", function () {
    availabilityNotification.hidden = true;
    document.querySelector(".quote-form button[type='submit']").focus();
  });
}
