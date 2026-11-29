// Client-side helpers. Validation here is a convenience only: the server validates everything again.
(function () {
  // Bootstrap form validation
  document.querySelectorAll('form.needs-validation').forEach(function (form) {
    form.addEventListener('submit', function (event) {
      if (!form.checkValidity()) { event.preventDefault(); event.stopPropagation(); }
      form.classList.add('was-validated');
    });
  });

  // Confirm dialogs: <button data-confirm="Are you sure?">
  document.addEventListener('click', function (event) {
    var el = event.target.closest('[data-confirm]');
    if (el && !window.confirm(el.getAttribute('data-confirm'))) { event.preventDefault(); }
  });

  // Quick table filter: <input data-filter-table="tableId">
  document.querySelectorAll('[data-filter-table]').forEach(function (input) {
    input.addEventListener('input', function () {
      var table = document.getElementById(input.getAttribute('data-filter-table'));
      var term = input.value.toLowerCase();
      table.querySelectorAll('tbody tr').forEach(function (row) {
        row.style.display = row.textContent.toLowerCase().indexOf(term) === -1 ? 'none' : '';
      });
    });
  });

  // Select-all checkbox: <input data-check-all="fieldName">
  document.querySelectorAll('[data-check-all]').forEach(function (box) {
    box.addEventListener('change', function () {
      document.querySelectorAll('input[name="' + box.getAttribute('data-check-all') + '"]').forEach(function (c) { c.checked = box.checked; });
    });
  });

  // Alerts fade out after a few seconds (errors stay)
  setTimeout(function () {
    document.querySelectorAll('.alert-success, .alert-info').forEach(function (a) {
      if (window.bootstrap) { bootstrap.Alert.getOrCreateInstance(a).close(); }
    });
  }, 6000);
})();
