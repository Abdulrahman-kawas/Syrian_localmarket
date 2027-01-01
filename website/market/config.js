// Where the server is. '' = no server: the page plays with samples kept in this browser, and says so.
// On the same address as the server: '/api/v1'. Elsewhere: 'https://api.example.com/api/v1'
// (then add this page's address to CORS_ORIGINS on the server).
export const API = '';
// Without a server nothing is sent: everybody gets in with this one code, and the page says so. A real server makes its own codes.
export const SAMPLE_CODE = '246810';
// Address of the app, for "I have food". '' hides the button.
export const APP = '';
// Our pages elsewhere, for "write to us" on the first page. An empty one is shown as "soon", without a link.
// WhatsApp: 'https://wa.me/963...' (the number with the country and no zeros before it), Instagram and Facebook: the address of the page.
export const SOCIAL = { whatsapp: '', instagram: '', facebook: '' };
