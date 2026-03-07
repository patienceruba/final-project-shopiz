/**
 * Professional E-commerce Navigation
 * Handles all interactive elements
 */

document.addEventListener('DOMContentLoaded', function() {
    'use strict';
    
    // ===== DOM Elements =====
    const elements = {
        // Header
        menuToggle: document.getElementById('menuToggle'),
        navMenu: document.getElementById('navMenu'),
        
        // Profile
        profileTrigger: document.getElementById('profileTrigger'),
        profileMenu: document.getElementById('profileMenu'),
        
        // Chatbot - FIXED SELECTORS
        chatbotBtn: document.getElementById('chatbotBtn'),
        chatWrapper: document.getElementById('chatWrapper'),
        chatForm: document.getElementById('chatForm'),
        chatInput: document.getElementById('chatInput'),
        chatSend: document.getElementById('chatSend'),
        chatMessages: document.getElementById('chatMessages'),
        statusDot: document.querySelector('.status-dot'),
        statusText: document.querySelector('.status-text'),
        currentTime: document.getElementById('currentTime'),
        
        // Dropdowns
        navDropdowns: document.querySelectorAll('.nav-item.dropdown')
    };
    
    // Log elements for debugging
    console.log('Chatbot Button:', elements.chatbotBtn);
    console.log('Chat Wrapper:', elements.chatWrapper);
    
    // ===== Utility Functions =====
    const utils = {
        // Check if mobile view
        isMobile: () => window.innerWidth <= 768,
        
        // Format time
        formatTime: () => {
            return new Date().toLocaleTimeString([], {
                hour: '2-digit',
                minute: '2-digit'
            });
        },
        
        // Debounce function
        debounce: (func, wait) => {
            let timeout;
            return function executedFunction(...args) {
                const later = () => {
                    clearTimeout(timeout);
                    func(...args);
                };
                clearTimeout(timeout);
                timeout = setTimeout(later, wait);
            };
        }
    };
    
    // ===== MOBILE MENU =====
    if (elements.menuToggle && elements.navMenu) {
        // Toggle menu
        elements.menuToggle.addEventListener('click', (e) => {
            e.stopPropagation();
            elements.navMenu.classList.toggle('active');
            
            // Animate hamburger
            const spans = elements.menuToggle.querySelectorAll('span');
            if (elements.navMenu.classList.contains('active')) {
                spans[0].style.transform = 'rotate(45deg) translate(6px, 6px)';
                spans[1].style.opacity = '0';
                spans[2].style.transform = 'rotate(-45deg) translate(6px, -6px)';
            } else {
                spans[0].style.transform = 'none';
                spans[1].style.opacity = '1';
                spans[2].style.transform = 'none';
            }
        });
        
        // Close menu when clicking outside
        document.addEventListener('click', (e) => {
            if (!elements.navMenu.contains(e.target) && 
                !elements.menuToggle.contains(e.target)) {
                elements.navMenu.classList.remove('active');
                
                // Reset hamburger
                const spans = elements.menuToggle.querySelectorAll('span');
                spans[0].style.transform = 'none';
                spans[1].style.opacity = '1';
                spans[2].style.transform = 'none';
            }
        });
        
        // Close menu when clicking a link (mobile)
        elements.navMenu.querySelectorAll('.nav-link').forEach(link => {
            link.addEventListener('click', () => {
                if (utils.isMobile()) {
                    elements.navMenu.classList.remove('active');
                    
                    // Reset hamburger
                    const spans = elements.menuToggle.querySelectorAll('span');
                    spans[0].style.transform = 'none';
                    spans[1].style.opacity = '1';
                    spans[2].style.transform = 'none';
                }
            });
        });
    }
    
    // ===== PROFILE DROPDOWN =====
    if (elements.profileTrigger && elements.profileMenu) {
        const profileDropdown = elements.profileTrigger.closest('.profile-dropdown');
        
        elements.profileTrigger.addEventListener('click', (e) => {
            e.stopPropagation();
            profileDropdown.classList.toggle('active');
        });
        
        // Close when clicking outside
        document.addEventListener('click', (e) => {
            if (!profileDropdown.contains(e.target)) {
                profileDropdown.classList.remove('active');
            }
        });
        
        // Close on escape key
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') {
                profileDropdown.classList.remove('active');
            }
        });
    }
    
    // ===== CATEGORY DROPDOWN (Mobile) =====
    elements.navDropdowns.forEach(dropdown => {
        const toggle = dropdown.querySelector('.dropdown-toggle');
        
        if (toggle) {
            toggle.addEventListener('click', (e) => {
                if (utils.isMobile()) {
                    e.preventDefault();
                    e.stopPropagation();
                    dropdown.classList.toggle('active');
                    
                    // Rotate icon
                    const icon = toggle.querySelector('.dropdown-icon');
                    if (icon) {
                        icon.style.transform = dropdown.classList.contains('active') 
                            ? 'rotate(180deg)' 
                            : 'rotate(0)';
                    }
                }
            });
        }
    });
    
    // ===== CHATBOT - FIXED VERSION =====
    if (elements.chatbotBtn && elements.chatWrapper) {
        console.log('Chatbot initialized');
        
        const conversationId = "12345";
        const username = elements.chatWrapper.dataset.username || "guest";
        let chatSocket = null;
        
        // FIXED: Toggle chat with proper event handling
        elements.chatbotBtn.addEventListener('click', function(e) {
            e.preventDefault();
            e.stopPropagation();
            console.log('Chatbot button clicked');
            
            // Toggle active class
            elements.chatWrapper.classList.toggle('active');
            console.log('Chat wrapper active:', elements.chatWrapper.classList.contains('active'));
            
            // Focus input when chat opens
            if (elements.chatWrapper.classList.contains('active') && elements.chatInput) {
                setTimeout(() => {
                    elements.chatInput.focus();
                }, 300);
            }
        });
        
        // FIXED: Close chat when clicking outside
        document.addEventListener('click', function(e) {
            if (elements.chatWrapper && elements.chatbotBtn) {
                // Check if click is outside both chat wrapper and chatbot button
                if (!elements.chatWrapper.contains(e.target) && 
                    !elements.chatbotBtn.contains(e.target)) {
                    
                    if (elements.chatWrapper.classList.contains('active')) {
                        console.log('Closing chat - clicked outside');
                        elements.chatWrapper.classList.remove('active');
                    }
                }
            }
        });
        
        // Prevent closing when clicking inside chat wrapper
        if (elements.chatWrapper) {
            elements.chatWrapper.addEventListener('click', function(e) {
                e.stopPropagation();
            });
        }
        
        // Update current time
        if (elements.currentTime) {
            elements.currentTime.textContent = utils.formatTime();
            setInterval(() => {
                if (elements.currentTime) {
                    elements.currentTime.textContent = utils.formatTime();
                }
            }, 60000);
        }
        
        // Scroll chat to bottom
        const scrollChat = () => {
            if (elements.chatMessages) {
                elements.chatMessages.scrollTop = elements.chatMessages.scrollHeight;
            }
        };
        
        // Add message to chat
        const addMessage = (content, isUser = false) => {
            if (!elements.chatMessages) return;
            
            const messageDiv = document.createElement('div');
            messageDiv.classList.add('message', isUser ? 'sent' : 'received');
            
            const time = utils.formatTime();
            
            messageDiv.innerHTML = `
                <div class="message-content">
                    <p>${content}</p>
                    <span class="message-time">${time}</span>
                </div>
            `;
            
            elements.chatMessages.appendChild(messageDiv);
            scrollChat();
        };
        
        // WebSocket connection
        const protocol = window.location.protocol === "https:" ? "wss" : "ws";
        const wsUrl = `${protocol}://${window.location.host}/ws/chat/${conversationId}/`;
        
        const connectWebSocket = () => {
            try {
                chatSocket = new WebSocket(wsUrl);
                
                chatSocket.onopen = () => {
                    console.log('WebSocket connected');
                    if (elements.statusDot) {
                        elements.statusDot.classList.add('online');
                        elements.statusDot.style.backgroundColor = '#10b981';
                    }
                    if (elements.statusText) {
                        elements.statusText.textContent = 'Online';
                    }
                };
                
                chatSocket.onmessage = (e) => {
                    try {
                        const data = JSON.parse(e.data);
                        addMessage(data.message, false);
                    } catch (error) {
                        console.error('Error parsing message:', error);
                        addMessage(e.data, false);
                    }
                };
                
                chatSocket.onerror = (error) => {
                    console.error('WebSocket error:', error);
                    if (elements.statusDot) {
                        elements.statusDot.classList.remove('online');
                        elements.statusDot.style.backgroundColor = '#ef4444';
                    }
                    if (elements.statusText) {
                        elements.statusText.textContent = 'Error';
                    }
                };
                
                chatSocket.onclose = () => {
                    console.log('WebSocket disconnected');
                    if (elements.statusDot) {
                        elements.statusDot.classList.remove('online');
                        elements.statusDot.style.backgroundColor = '#ef4444';
                    }
                    if (elements.statusText) {
                        elements.statusText.textContent = 'Offline';
                    }
                };
                
            } catch (error) {
                console.error('Error creating WebSocket:', error);
            }
        };
        
        // Send message
        if (elements.chatForm && elements.chatInput && elements.chatSend) {
            elements.chatForm.addEventListener('submit', (e) => {
                e.preventDefault();
                
                const message = elements.chatInput.value.trim();
                if (!message) return;
                
                elements.chatSend.disabled = true;
                
                try {
                    if (chatSocket && chatSocket.readyState === WebSocket.OPEN) {
                        chatSocket.send(JSON.stringify({
                            message: message,
                            sender: username
                        }));
                        addMessage(message, true);
                    } else {
                        // Fallback
                        addMessage(message, true);
                        setTimeout(() => {
                            addMessage('I received your message: ' + message, false);
                        }, 1000);
                    }
                    
                    elements.chatInput.value = '';
                    
                } catch (error) {
                    console.error('Error sending message:', error);
                } finally {
                    elements.chatSend.disabled = false;
                }
            });
            
            // Enter key handling
            elements.chatInput.addEventListener('keydown', (e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    elements.chatForm.dispatchEvent(new Event('submit'));
                }
            });
        }
        
        // Initialize WebSocket
        connectWebSocket();
        
        // Auto-reconnect
        setInterval(() => {
            if (chatSocket && (chatSocket.readyState === WebSocket.CLOSED || 
                chatSocket.readyState === WebSocket.CLOSING)) {
                console.log('Attempting to reconnect WebSocket...');
                connectWebSocket();
            }
        }, 10000);
    } else {
        console.error('Chatbot elements not found!');
        console.log('chatbotBtn:', elements.chatbotBtn);
        console.log('chatWrapper:', elements.chatWrapper);
    }
    
    // ===== SCROLL EFFECT =====
    const handleScroll = () => {
        const header = document.querySelector('.header');
        const navbar = document.querySelector('.navbar');
        
        if (!header || !navbar) return;
        
        if (window.scrollY > 100) {
            header.style.transform = 'translateY(-100%)';
            navbar.style.top = '0';
        } else {
            header.style.transform = 'translateY(0)';
            navbar.style.top = 'var(--header-height)';
        }
    };
    
    window.addEventListener('scroll', utils.debounce(handleScroll, 10));
    
    // ===== WINDOW RESIZE =====
    const handleResize = () => {
        // Reset mobile menu on resize
        if (!utils.isMobile() && elements.navMenu) {
            elements.navMenu.classList.remove('active');
            
            // Reset hamburger
            if (elements.menuToggle) {
                const spans = elements.menuToggle.querySelectorAll('span');
                spans[0].style.transform = 'none';
                spans[1].style.opacity = '1';
                spans[2].style.transform = 'none';
            }
            
            // Reset dropdowns
            elements.navDropdowns.forEach(dropdown => {
                dropdown.classList.remove('active');
                const icon = dropdown.querySelector('.dropdown-icon');
                if (icon) {
                    icon.style.transform = 'rotate(0)';
                }
            });
        }
    };
    
    window.addEventListener('resize', utils.debounce(handleResize, 150));
    
    // ===== ACTIVE LINK HIGHLIGHTING =====
    const highlightActiveLink = () => {
        const currentPath = window.location.pathname;
        
        document.querySelectorAll('.nav-link').forEach(link => {
            link.classList.remove('active');
            
            if (link.getAttribute('href') === currentPath) {
                link.classList.add('active');
            }
        });
    };
    
    highlightActiveLink();
});