document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('signupForm');
    const passwordToggle = document.getElementById('passwordToggle');
    const passwordInput = document.getElementById('password');
    const confirmPasswordInput = document.getElementById('confirmPassword');
    const strengthMeter = document.getElementById('strengthMeter');
    const passwordHints = document.getElementById('passwordHints');
    const eyeIcon = passwordToggle.querySelector('i');
    const toast = document.getElementById('toast');
    
    // Show toast notification
    function showToast(message, isSuccess = true) {
        toast.textContent = message;
        toast.style.background = isSuccess ? '#2ecc71' : '#e74c3c';
        toast.classList.add('show');
        
        setTimeout(() => {
            toast.classList.remove('show');
        }, 3000);
    }
    
    // Toggle password visibility
    passwordToggle.addEventListener('click', function() {
        if (passwordInput.type === 'password') {
            passwordInput.type = 'text';
            confirmPasswordInput.type = 'text';
            eyeIcon.classList.remove('fa-eye');
            eyeIcon.classList.add('fa-eye-slash');
        } else {
            passwordInput.type = 'password';
            confirmPasswordInput.type = 'password';
            eyeIcon.classList.remove('fa-eye-slash');
            eyeIcon.classList.add('fa-eye');
        }
    });
    
    // Enhanced password strength meter
    passwordInput.addEventListener('input', function() {
        const password = passwordInput.value;
        let strength = 0;
        let hints = [];
        
        // Length check
        if (password.length >= 8) {
            strength += 20;
        } else {
            hints.push('at least 8 characters');
        }
        
        // uppercase check
        if (/[A-Z]/.test(password)) {
            strength += 20;
        } else {
            hints.push('one uppercase letter');
        }
        
        // lowercase check
        if (/[a-z]/.test(password)) {
            strength += 20;
        } else {
            hints.push('one lowercase letter');
        }
        
        // number check
        if (/[0-9]/.test(password)) {
            strength += 20;
        } else {
            hints.push('one number');
        }
        
        // special char check
        if (/[^A-Za-z0-9]/.test(password)) {
            strength += 20;
        } else {
            hints.push('one special character');
        }
        
        // Update strength meter
        strengthMeter.style.width = strength + '%';
        
        if (strength < 40) {
            strengthMeter.style.background = '#e74c3c';
        } else if (strength < 80) {
            strengthMeter.style.background = '#f39c12';
        } else {
            strengthMeter.style.background = '#2ecc71';
        }
        
        // Update hints
        if (password.length > 0 && hints.length > 0) {
            passwordHints.textContent = 'Include ' + hints.join(', ');
            passwordHints.style.color = '#e74c3c';
        } else if (password.length === 0) {
            passwordHints.textContent = 'Use 8+ characters with a mix of letters, numbers & symbols';
            passwordHints.style.color = '#97a5b4';
        } else {
            passwordHints.textContent = 'Strong password!';
            passwordHints.style.color = '#2ecc71';
        }
    });
    
    // Form validation
    form.addEventListener('submit', function(e) {
        e.preventDefault();
        
        const password = passwordInput.value;
        const confirmPassword = confirmPasswordInput.value;
        
        if (password !== confirmPassword) {
            showToast('Passwords do not match!', false);
            confirmPasswordInput.focus();
            return;
        }
        
        // Check password strength
        if (password.length < 8) {
            showToast('Please use a stronger password (at least 8 characters)', false);
            passwordInput.focus();
            return;
        }
        
        // Check if terms are accepted
        if (!document.getElementById('terms').checked) {
            showToast('Please accept the Terms of Service and Privacy Policy', false);
            return;
        }
        
        // Simulate successful form submission
        showToast('Account created successfully! We have sent Activation email on .', true);
        
        // Reset form
        setTimeout(() => {
            form.reset();
            strengthMeter.style.width = '0';
            passwordHints.textContent = 'Use 8+ characters with a mix of letters, numbers & symbols';
            passwordHints.style.color = '#97a5b4';
        }, 2000);
    });
    
    // Add click events to social buttons
    document.querySelectorAll('.social-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const brand = this.classList[1];
            showToast(`Signing up with ${brand.charAt(0).toUpperCase() + brand.slice(1)}`);
        });
    });
    
    // Add input field animations
    const inputs = document.querySelectorAll('input');
    inputs.forEach(input => {
        input.addEventListener('focus', function() {
            this.parentElement.style.transform = 'translateY(-2px)';
            this.parentElement.style.transition = 'transform 0.3s';
        });
        
        input.addEventListener('blur', function() {
            this.parentElement.style.transform = 'translateY(0)';
        });
    });
});