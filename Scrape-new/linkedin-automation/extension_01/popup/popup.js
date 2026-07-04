import { apiService } from '../utils/api.js';

// Screens
const loginScreen = document.getElementById('loginScreen');
const registerScreen = document.getElementById('registerScreen');
const mainScreen = document.getElementById('mainScreen');

// Login elements
const loginBtn = document.getElementById('loginBtn');
const emailInput = document.getElementById('email');
const passwordInput = document.getElementById('password');

// Register elements
const registerBtn = document.getElementById('registerBtn');
const regEmailInput = document.getElementById('regEmail');
const regPasswordInput = document.getElementById('regPassword');
const regConfirmPasswordInput = document.getElementById('regConfirmPassword');

// Navigation
const showRegisterLink = document.getElementById('showRegister');
const showLoginLink = document.getElementById('showLogin');

// Main screen elements
const startBtn = document.getElementById('startBtn');
const stopBtn = document.getElementById('stopBtn');
const logoutBtn = document.getElementById('logoutBtn');
const creditsSpan = document.getElementById('credits');
const connectionsSpan = document.getElementById('connections-today');
const userPlanSpan = document.getElementById('userPlan');
const messageInput = document.getElementById('connectionMessage');
const limitInput = document.getElementById('dailyLimit');

// State
let isRunning = false;

// Initialize
document.addEventListener('DOMContentLoaded', async () => {
    const currentUser = await apiService.getCurrentUser();
    if (currentUser) {
        showScreen('main');
        updateUserInterface(currentUser);
    } else {
        showScreen('login');
    }
});

// Screen navigation
function showScreen(screenName) {
    loginScreen.classList.add('hidden');
    registerScreen.classList.add('hidden');
    mainScreen.classList.add('hidden');

    switch(screenName) {
        case 'login':
            loginScreen.classList.remove('hidden');
            break;
        case 'register':
            registerScreen.classList.remove('hidden');
            break;
        case 'main':
            mainScreen.classList.remove('hidden');
            break;
    }
}

// Update UI with user data
function updateUserInterface(user) {
    userPlanSpan.textContent = user.plan;
    creditsSpan.textContent = user.credits;
    connectionsSpan.textContent = user.connectionsToday;
    limitInput.value = user.dailyLimit;
}

// Event Listeners
loginBtn.addEventListener('click', async () => {
    try {
        const user = await apiService.loginUser(
            emailInput.value,
            passwordInput.value
        );
        showScreen('main');
        updateUserInterface(user);
    } catch (error) {
        alert(error.message);
    }
});

registerBtn.addEventListener('click', async () => {
    if (regPasswordInput.value !== regConfirmPasswordInput.value) {
        alert("Passwords don't match!");
        return;
    }

    try {
        await apiService.registerUser(
            regEmailInput.value,
            regPasswordInput.value
        );
        alert('Registration successful! Please login.');
        showScreen('login');
    } catch (error) {
        alert(error.message);
    }
});

logoutBtn.addEventListener('click', async () => {
    await apiService.logout();
    showScreen('login');
});

startBtn.addEventListener('click', async () => {
    const currentUser = await apiService.getCurrentUser();
    
    if (currentUser.credits <= 0) {
        alert('No credits remaining!');
        return;
    }

    isRunning = true;
    startBtn.disabled = true;
    stopBtn.disabled = false;

    const settings = {
        connectionMessage: messageInput.value,
        dailyLimit: parseInt(limitInput.value),
        userId: currentUser.id
    };

    chrome.runtime.sendMessage({
        action: 'START_AUTOMATION',
        settings: settings
    });
});

stopBtn.addEventListener('click', () => {
    isRunning = false;
    startBtn.disabled = false;
    stopBtn.disabled = true;

    chrome.runtime.sendMessage({
        action: 'STOP_AUTOMATION'
    });
});

// Navigation links
showRegisterLink.addEventListener('click', () => showScreen('register'));
showLoginLink.addEventListener('click', () => showScreen('login'));

// Listen for updates from background script
chrome.runtime.onMessage.addListener(async (message) => {
    if (message.type === 'UPDATE_CONNECTIONS' || message.type === 'UPDATE_CREDITS') {
        const currentUser = await apiService.getCurrentUser();
        if (currentUser) {
            updateUserInterface(currentUser);
        }
    }
});