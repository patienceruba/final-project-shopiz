// Chatbot toggle
const chatbot = document.getElementById("chatbot");
const chatbox = document.getElementById("chatbox");
const chatboxClose = document.getElementById("chatbox-close");
chatbot.addEventListener("click", () => chatbox.classList.toggle("active"));
chatboxClose.addEventListener("click", () => chatbox.classList.remove("active"));

// Profile dropdown toggle
const accountIcon = document.getElementById('account-icon');
const dropdownMenu = document.getElementById('dropdown-menu');
if(accountIcon) {
    accountIcon.addEventListener('click', () => {
        dropdownMenu.classList.toggle('active');
    });
}

// Hide dropdown when clicking outside
document.addEventListener('click', (e) => {
    if(accountIcon && !accountIcon.contains(e.target) && !dropdownMenu.contains(e.target)) {
        dropdownMenu.classList.remove('active');
    }
});

// Navbar toggle (mobile)
const menuToggle = document.getElementById('menu-toggle');
const navMenu = document.getElementById('nav-menu');
menuToggle.addEventListener('click', () => navMenu.classList.toggle('active'));

// Mobile dropdown toggle
document.querySelectorAll('.nav-dropdown > a').forEach(link => {
    link.addEventListener('click', e => {
        if(window.innerWidth <= 768) {
            e.preventDefault();
            const menu = link.nextElementSibling;
            menu.classList.toggle('active');
        }
    });
});
console.log("available and printed")