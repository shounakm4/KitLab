// move keyboard users to the error summary after the server rejects a form
// the error links and inline messages also work without javascript
const formErrors = document.getElementById("form-errors");
if (formErrors) formErrors.focus();
