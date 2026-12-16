const form = document.querySelector('.forms form');
const forget = document.getElementById('forget');
const previous = document.getElementById('previous');
forget?.addEventListener('click', () => { window.location.href = '/forget'; });
previous?.addEventListener('click', () => {
  if (window.history.length > 1) window.history.back(); else window.location.href = '/';
});
form?.addEventListener('submit', async (event) => {
  event.preventDefault();
  const email = form.querySelector('input[type="email"]').value.trim();
  const password = form.querySelector('input[type="password"]').value;
  try {
    const response = await fetch('/login_request', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({email,password})});
    const data = await response.json();
    if (!response.ok || !data.ok) { alert(data.message || 'Login failed.'); return; }
    window.location.href = '/dashboard';
  } catch (error) { console.error(error); alert('Unable to connect to the server.'); }
});
