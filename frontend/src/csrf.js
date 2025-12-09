export async function getCsrfToken() {
  const response = await fetch('http://127.0.0.1:8000/csrf-token/', {
    credentials: 'include',
  });
  const data = await response.json();
  return data.csrfToken;
}