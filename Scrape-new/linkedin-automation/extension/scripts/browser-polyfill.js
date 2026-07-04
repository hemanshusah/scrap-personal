// Browser compatibility layer
const browserAPI = {
    runtime: {},
    storage: {},
    tabs: {},
    
    // Initialize the appropriate browser API
    init() {
        // Detect browser environment
        if (typeof chrome !== 'undefined') {
            if (navigator.userAgent.includes('Firefox')) {
                // Firefox
                this.initFirefox();
            } else if (navigator.userAgent.includes('Edg/')) {
                // Edge
                this.initChrome();
            } else if (navigator.userAgent.includes('Brave')) {
                // Brave
                this.initBrave();
            } else {
                // Chrome and others
                this.initChrome();
            }
        } else if (typeof browser !== 'undefined') {
            // Firefox fallback
            this.initFirefox();
        }
    },

    // Chrome/Brave initialization
    initChrome() {
        this.runtime = {
            sendMessage: chrome.runtime.sendMessage.bind(chrome.runtime),
            onMessage: {
                addListener: chrome.runtime.onMessage.addListener.bind(chrome.runtime.onMessage)
            }
        };

        this.storage = {
            local: {
                get: chrome.storage.local.get.bind(chrome.storage.local),
                set: chrome.storage.local.set.bind(chrome.storage.local)
            },
            sync: {
                get: chrome.storage.sync.get.bind(chrome.storage.sync),
                set: chrome.storage.sync.set.bind(chrome.storage.sync)
            }
        };

        this.tabs = {
            query: chrome.tabs.query.bind(chrome.tabs),
            create: chrome.tabs.create.bind(chrome.tabs),
            update: chrome.tabs.update.bind(chrome.tabs),
            sendMessage: chrome.tabs.sendMessage.bind(chrome.tabs)
        };
    },

    // Firefox initialization
    initFirefox() {
        this.runtime = {
            sendMessage: browser.runtime.sendMessage.bind(browser.runtime),
            onMessage: {
                addListener: browser.runtime.onMessage.addListener.bind(browser.runtime.onMessage)
            }
        };

        this.storage = {
            local: {
                get: browser.storage.local.get.bind(browser.storage.local),
                set: browser.storage.local.set.bind(browser.storage.local)
            },
            sync: {
                get: browser.storage.sync.get.bind(browser.storage.sync),
                set: browser.storage.sync.set.bind(browser.storage.sync)
            }
        };

        this.tabs = {
            query: browser.tabs.query.bind(browser.tabs),
            create: browser.tabs.create.bind(browser.tabs),
            update: browser.tabs.update.bind(browser.tabs),
            sendMessage: browser.tabs.sendMessage.bind(browser.tabs)
        };
    },

    // Brave-specific initialization
    initBrave() {
        // Brave uses Chrome's API but might need specific handling
        this.initChrome();
        
        // Add Brave-specific error handling
        const originalSendMessage = this.runtime.sendMessage;
        this.runtime.sendMessage = async (...args) => {
            try {
                return await originalSendMessage(...args);
            } catch (error) {
                if (error.message.includes('shield')) {
                    console.warn('Brave Shield might be blocking some features');
                }
                throw error;
            }
        };
    },

    // Helper functions
    async isShieldsUp() {
        if (navigator.userAgent.includes('Brave')) {
            try {
                // Try to detect if Brave Shields are up
                const navigator = window.navigator;
                return navigator.brave && await navigator.brave.isBrave();
            } catch {
                return false;
            }
        }
        return false;
    },

    // Brave-specific workarounds
    async handleBraveShields() {
        if (await this.isShieldsUp()) {
            console.warn('Brave Shields detected. Some features might be limited.');
            // Implement any necessary workarounds
        }
    }
};

// Initialize the browser API
browserAPI.init();

// Make it globally available
window.browserAPI = browserAPI;