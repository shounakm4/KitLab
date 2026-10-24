// this file stops the customer picking an end date before the start date
// it is the only javascript we use so far, everything else is plain django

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

function updateLimits() {
  const today = todayString();

  // the start date can not be in the past
  startInput.min = today;

  // the end date can not be before the start date, or before today if no start is picked yet
  endInput.min = startInput.value || today;

  // if an end date was already chosen and is now too early, clear it so the customer picks again
  if (endInput.value && endInput.value < endInput.min) {
    endInput.value = "";
  }
}

// only run if the page has both date fields
if (startInput && endInput) {
  // run once when the page loads, then again every time the start date changes
  updateLimits();
  startInput.addEventListener("change", updateLimits);
}
