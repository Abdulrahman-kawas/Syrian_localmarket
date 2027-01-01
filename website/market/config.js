// Where the server is. '' = no server: the page plays with samples kept in this browser, and says so.
// On the same address as the server: '/api/v1'. Elsewhere: 'https://api.example.com/api/v1'
// (then add this page's address to CORS_ORIGINS on the server).
export const API = '';
// Without a server nothing is sent: everybody gets in with this one code, and the page says so. A real server makes its own codes.
export const SAMPLE_CODE = '246810';
// Address of the app, for "I have food". '' hides the button.
export const APP = '';
