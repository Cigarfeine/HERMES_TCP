(function () {
  'use strict';

  // Navigation opens the LAN host directly. No address or name is sent to GitHub.
  function parsePrivateIpv4(raw) {
    const match = /^(?:http:\/\/)?([0-9.]+)(?::8890)?\/?$/.exec(String(raw || '').trim());
    const parts = match ? match[1].split('.') : [];
    const nums = parts.map(Number);
    const a = nums[0];
    const b = nums[1];
    const local =
      a === 10 ||
      (a === 172 && b >= 16 && b <= 31) ||
      (a === 192 && b === 168) ||
      (match && match[1] === '127.0.0.1');

    if (
      parts.length !== 4 ||
      parts.some(function (p) { return !/^(0|[1-9]\d{0,2})$/.test(p) || Number(p) > 255; }) ||
      !local
    ) {
      return null;
    }
    return match[1];
  }

  function bindJoinForm(formId, inputId, feedbackId) {
    const form = document.getElementById(formId);
    const input = document.getElementById(inputId);
    const feedback = document.getElementById(feedbackId);
    if (!form || !input || !feedback) return;

    form.addEventListener('submit', function (event) {
      event.preventDefault();
      const ip = parsePrivateIpv4(input.value);
      if (!ip) {
        feedback.textContent = 'Enter the private Wi-Fi address shown by Hermes on the laptop.';
        feedback.classList.add('is-error');
        return;
      }
      feedback.textContent = '';
      feedback.classList.remove('is-error');
      location.assign('http://' + ip + ':8890/');
    });
  }

  bindJoinForm('launch', 'host', 'problem');
  bindJoinForm('toast-join-form', 'toast-ip', 'toast-feedback');
})();
