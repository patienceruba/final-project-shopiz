// static/store/js/chatbot.js
document.addEventListener('DOMContentLoaded', function() {
    const chatbox = document.getElementById('chatbox');
    if (!chatbox) return;
    
    const conversationId = chatbox.dataset.conversation;
    const username = chatbox.dataset.username;
    
    // Don't initialize if no valid conversation ID
    if (!conversationId || conversationId === '0' || conversationId === 'None') {
        console.log('No valid conversation ID available');
        disableChatbot();
        return;
    }
    
    const chatboxMessages = document.getElementById('chatbox-messages');
    const chatboxInput = chatbox.querySelector('input');
    const chatboxButton = chatbox.querySelector('button');
    
    let chatSocket = null;

    // Initialize WebSocket connection
    function connect() {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${protocol}//${window.location.host}/ws/chat/${conversationId}/`;
        
        console.log('Connecting to WebSocket:', wsUrl);
        chatSocket = new WebSocket(wsUrl);

        chatSocket.onopen = function(e) {
            console.log('WebSocket connection established');
        };

        chatSocket.onmessage = function(e) {
            try {
                const data = JSON.parse(e.data);
                displayMessage(data);
                scrollToBottom();
            } catch (error) {
                console.error('Error parsing message:', error);
            }
        };

        chatSocket.onclose = function(e) {
            console.log('WebSocket connection closed');
        };

        chatSocket.onerror = function(e) {
            console.error('WebSocket error:', e);
        };
    }

    // Display a message in the chatbox
    function displayMessage(data) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${data.sender === username ? 'sent' : 'received'}`;
        
        messageDiv.innerHTML = `
            <div class="message-content">
                <span class="message-text">${escapeHtml(data.message)}</span>
                <span class="message-time">${formatTime(data.timestamp || new Date().toISOString())}</span>
            </div>
        `;
        
        chatboxMessages.appendChild(messageDiv);
    }

    // Send a message
    function sendMessage() {
        const message = chatboxInput.value.trim();
        if (message) {
            if (chatSocket && chatSocket.readyState === WebSocket.OPEN) {
                // Send via WebSocket if available
                const messageData = {
                    'message': message,
                    'sender': username,
                    'conversation_id': conversationId
                };
                chatSocket.send(JSON.stringify(messageData));
            } else {
                // Fallback to HTTP API
                sendMessageViaAPI(message);
            }
            
            // Display message immediately for better UX
            displayMessage({
                message: message,
                sender: username,
                timestamp: new Date().toISOString()
            });
            scrollToBottom();
            
            chatboxInput.value = '';
        }
    }

    // Fallback API for sending messages
    function sendMessageViaAPI(message) {
        fetch(`/api/chat/${conversationId}/send/`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCSRFToken()
            },
            body: JSON.stringify({
                message: message
            })
        })
        .then(response => response.json())
        .then(data => {
            if (!data.success) {
                console.error('Failed to send message:', data.error);
            }
        })
        .catch(error => {
            console.error('Error sending message:', error);
        });
    }

    // Get CSRF token for API requests
    function getCSRFToken() {
        return document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
    }

    // Scroll to bottom of chat messages
    function scrollToBottom() {
        chatboxMessages.scrollTop = chatboxMessages.scrollHeight;
    }

    // Utility function to escape HTML
    function escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    // Format timestamp
    function formatTime(timestamp) {
        try {
            const date = new Date(timestamp);
            return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
        } catch (e) {
            return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
        }
    }

    // Disable chatbot if no conversation
    function disableChatbot() {
        const chatbot = document.getElementById('chatbot');
        if (chatbot) {
            chatbot.style.opacity = '0.5';
            chatbot.style.cursor = 'not-allowed';
            chatbot.onclick = function(e) {
                e.preventDefault();
                alert('Chat service is currently unavailable. Please try again later.');
            };
        }
    }

    // Event listeners
    chatboxButton.addEventListener('click', sendMessage);
    
    chatboxInput.addEventListener('keypress', function(e) {
        if (e.key === 'Enter') {
            sendMessage();
        }
    });

    // Initialize connection when chatbox is opened
    const chatbotBtn = document.getElementById('chatbot');
    if (chatbotBtn) {
        chatbotBtn.addEventListener('click', function() {
            if (!chatSocket || chatSocket.readyState === WebSocket.CLOSED) {
                connect();
            }
        });
    }

    // Close button functionality
    const chatboxClose = document.getElementById('chatbox-close');
    if (chatboxClose) {
        chatboxClose.addEventListener('click', function() {
            chatbox.classList.remove('active');
            if (chatSocket) {
                chatSocket.close();
            }
        });
    }

    // Handle page visibility change
    document.addEventListener('visibilitychange', function() {
        if (!document.hidden && (!chatSocket || chatSocket.readyState === WebSocket.CLOSED)) {
            connect();
        }
    });

    // Handle page reload/closing
    window.addEventListener('beforeunload', function() {
        if (chatSocket) {
            chatSocket.close();
        }
    });
});