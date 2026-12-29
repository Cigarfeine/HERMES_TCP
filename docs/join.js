// Navigation opens the LAN host directly. No address or name is sent to GitHub.
document.querySelector('#launch').addEventListener('submit', event => {
  event.preventDefault();
  const match = /^(?:http:\/\/)?([0-9.]+)(?::8890)?\/?$/.exec(document.querySelector('#host').value.trim());
  const parts = match ? match[1].split('.') : [];
  const [a,b] = parts.map(Number);
  const local = a === 10 || (a === 172 && b >= 16 && b <= 31) ||
                (a === 192 && b === 168) || match?.[1] === '127.0.0.1';
  if (parts.length !== 4 || parts.some(p => !/^(0|[1-9]\d{0,2})$/.test(p) || +p > 255) || !local) {
    document.querySelector('#problem').textContent = 'Enter the private Wi-Fi address shown by Hermes on the laptop.';
    return;
  }
  location.assign('http://' + match[1] + ':8890/');
});
