/**
 * Evidence Document Mapping System - Main JavaScript
 * Phase 7: Frontend Polish with Accessibility
 */

(function() {
    'use strict';

    // ==========================================================================
    // Global State
    // ==========================================================================
    const app = {
        initialized: false,
        modals: new Map(),
        dropdowns: new Map(),
        tooltips: new Map(),
    };

    // ==========================================================================
    // Utility Functions
    // ==========================================================================

    /**
     * Get CSRF token from cookie or meta tag
     */
    function getCSRFToken() {
        const tokenElement = document.querySelector('[name=csrfmiddlewaretoken]');
        if (tokenElement) {
            return tokenElement.value;
        }
        
        // Try to get from cookie
        const cookieValue = document.cookie
            .split('; ')
            .find(row => row.startsWith('csrftoken='))
            ?.split('=')[1];
        
        return cookieValue || '';
    }

    /**
     * Debounce function for performance optimization
     */
    function debounce(func, wait) {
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

    /**
     * Format file size in human-readable format
     */
    function formatFileSize(bytes) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }

    /**
     * Trap focus within an element (for modals, dropdowns)
     */
    function trapFocus(element) {
        const focusableElements = element.querySelectorAll(
            'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
        );
        const firstFocusable = focusableElements[0];
        const lastFocusable = focusableElements[focusableElements.length - 1];

        function handleTab(e) {
            if (e.key !== 'Tab') return;

            if (e.shiftKey) {
                if (document.activeElement === firstFocusable) {
                    e.preventDefault();
                    lastFocusable.focus();
                }
            } else {
                if (document.activeElement === lastFocusable) {
                    e.preventDefault();
                    firstFocusable.focus();
                }
            }
        }

        element.addEventListener('keydown', handleTab);
        return () => element.removeEventListener('keydown', handleTab);
    }

    /**
     * Announce to screen readers
     */
    function announce(message, priority = 'polite') {
        const announcer = document.getElementById('screen-reader-announcer') || createAnnouncer();
        announcer.textContent = '';
        announcer.setAttribute('aria-live', priority);
        setTimeout(() => {
            announcer.textContent = message;
        }, 100);
    }

    function createAnnouncer() {
        const announcer = document.createElement('div');
        announcer.id = 'screen-reader-announcer';
        announcer.className = 'sr-only';
        announcer.setAttribute('aria-live', 'polite');
        announcer.setAttribute('aria-atomic', 'true');
        document.body.appendChild(announcer);
        return announcer;
    }

    // ==========================================================================
    // Loading Overlay
    // ==========================================================================

    const LoadingOverlay = {
        element: null,

        init() {
            if (!this.element) {
                this.element = this.create();
                document.body.appendChild(this.element);
            }
        },

        create() {
            const overlay = document.createElement('div');
            overlay.className = 'loading-overlay';
            overlay.setAttribute('role', 'alert');
            overlay.setAttribute('aria-live', 'assertive');
            overlay.innerHTML = `
                <div class="loading-content">
                    <div class="loading-spinner"></div>
                    <p id="loading-message">Loading...</p>
                </div>
            `;
            return overlay;
        },

        show(message = 'Loading...') {
            this.init();
            const messageEl = this.element.querySelector('#loading-message');
            if (messageEl) {
                messageEl.textContent = message;
            }
            this.element.classList.add('active');
            document.body.style.overflow = 'hidden';
            announce(message, 'assertive');
        },

        hide() {
            if (this.element) {
                this.element.classList.remove('active');
                document.body.style.overflow = '';
                announce('Loading complete');
            }
        }
    };

    // ==========================================================================
    // Modal Management
    // ==========================================================================

    class Modal {
        constructor(element) {
            this.element = element;
            this.backdrop = null;
            this.isOpen = false;
            this.focusTrap = null;
            this.previousFocus = null;

            this.init();
        }

        init() {
            // Find or create close button
            const closeBtn = this.element.querySelector('[data-modal-close]');
            if (closeBtn) {
                closeBtn.addEventListener('click', () => this.close());
            }

            // Handle ESC key
            this.element.addEventListener('keydown', (e) => {
                if (e.key === 'Escape' && this.isOpen) {
                    this.close();
                }
            });
        }

        open() {
            if (this.isOpen) return;

            // Store current focus
            this.previousFocus = document.activeElement;

            // Create backdrop
            this.backdrop = document.createElement('div');
            this.backdrop.className = 'modal-backdrop';
            this.backdrop.addEventListener('click', () => this.close());
            document.body.appendChild(this.backdrop);

            // Show modal
            this.element.classList.add('active');
            this.element.setAttribute('aria-hidden', 'false');
            this.isOpen = true;

            // Prevent body scroll
            document.body.style.overflow = 'hidden';

            // Focus first focusable element
            const firstFocusable = this.element.querySelector(
                'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
            );
            if (firstFocusable) {
                setTimeout(() => firstFocusable.focus(), 100);
            }

            // Trap focus
            this.focusTrap = trapFocus(this.element);

            // Announce to screen readers
            announce('Dialog opened');
        }

        close() {
            if (!this.isOpen) return;

            // Remove backdrop
            if (this.backdrop) {
                this.backdrop.remove();
                this.backdrop = null;
            }

            // Hide modal
            this.element.classList.remove('active');
            this.element.setAttribute('aria-hidden', 'true');
            this.isOpen = false;

            // Restore body scroll
            document.body.style.overflow = '';

            // Remove focus trap
            if (this.focusTrap) {
                this.focusTrap();
                this.focusTrap = null;
            }

            // Restore focus
            if (this.previousFocus) {
                this.previousFocus.focus();
                this.previousFocus = null;
            }

            // Announce to screen readers
            announce('Dialog closed');
        }

        toggle() {
            if (this.isOpen) {
                this.close();
            } else {
                this.open();
            }
        }
    }

    // ==========================================================================
    // Dropdown Management
    // ==========================================================================

    class Dropdown {
        constructor(element) {
            this.element = element;
            this.toggle = element.querySelector('[data-dropdown-toggle]');
            this.menu = element.querySelector('[data-dropdown-menu]');
            this.isOpen = false;

            this.init();
        }

        init() {
            if (!this.toggle || !this.menu) return;

            // Setup ARIA attributes
            const menuId = this.menu.id || `dropdown-${Math.random().toString(36).substr(2, 9)}`;
            this.menu.id = menuId;
            this.toggle.setAttribute('aria-haspopup', 'true');
            this.toggle.setAttribute('aria-expanded', 'false');
            this.toggle.setAttribute('aria-controls', menuId);

            // Toggle on click
            this.toggle.addEventListener('click', (e) => {
                e.preventDefault();
                e.stopPropagation();
                this.toggle();
            });

            // Keyboard navigation
            this.toggle.addEventListener('keydown', (e) => {
                if (e.key === 'Enter' || e.key === ' ' || e.key === 'ArrowDown') {
                    e.preventDefault();
                    this.open();
                    this.focusFirstItem();
                }
            });

            // Menu keyboard navigation
            this.menu.addEventListener('keydown', (e) => {
                this.handleMenuKeydown(e);
            });

            // Close on outside click
            document.addEventListener('click', (e) => {
                if (!this.element.contains(e.target) && this.isOpen) {
                    this.close();
                }
            });
        }

        open() {
            if (this.isOpen) return;
            this.menu.classList.add('show');
            this.toggle.setAttribute('aria-expanded', 'true');
            this.isOpen = true;
            announce('Menu opened');
        }

        close() {
            if (!this.isOpen) return;
            this.menu.classList.remove('show');
            this.toggle.setAttribute('aria-expanded', 'false');
            this.isOpen = false;
            announce('Menu closed');
        }

        toggle() {
            if (this.isOpen) {
                this.close();
            } else {
                this.open();
            }
        }

        focusFirstItem() {
            const firstItem = this.menu.querySelector('[role="menuitem"]');
            if (firstItem) {
                firstItem.focus();
            }
        }

        handleMenuKeydown(e) {
            const items = Array.from(this.menu.querySelectorAll('[role="menuitem"]'));
            const currentIndex = items.indexOf(document.activeElement);

            switch (e.key) {
                case 'Escape':
                    e.preventDefault();
                    this.close();
                    this.toggle.focus();
                    break;
                case 'ArrowDown':
                    e.preventDefault();
                    const nextIndex = currentIndex < items.length - 1 ? currentIndex + 1 : 0;
                    items[nextIndex].focus();
                    break;
                case 'ArrowUp':
                    e.preventDefault();
                    const prevIndex = currentIndex > 0 ? currentIndex - 1 : items.length - 1;
                    items[prevIndex].focus();
                    break;
                case 'Home':
                    e.preventDefault();
                    items[0].focus();
                    break;
                case 'End':
                    e.preventDefault();
                    items[items.length - 1].focus();
                    break;
            }
        }
    }

    // ==========================================================================
    // Mobile Navigation
    // ==========================================================================

    function initMobileNav() {
        const toggle = document.querySelector('[data-nav-toggle]');
        const menu = document.querySelector('[data-nav-menu]');

        if (!toggle || !menu) return;

        toggle.setAttribute('aria-expanded', 'false');
        toggle.setAttribute('aria-controls', menu.id || 'nav-menu');

        toggle.addEventListener('click', () => {
            const isExpanded = toggle.getAttribute('aria-expanded') === 'true';
            toggle.setAttribute('aria-expanded', !isExpanded);
            menu.classList.toggle('expanded');
            announce(isExpanded ? 'Menu collapsed' : 'Menu expanded');
        });

        // Close on ESC
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && menu.classList.contains('expanded')) {
                toggle.setAttribute('aria-expanded', 'false');
                menu.classList.remove('expanded');
                toggle.focus();
                announce('Menu collapsed');
            }
        });
    }

    // ==========================================================================
    // Alert/Message Auto-dismiss
    // ==========================================================================

    function initAlerts() {
        const alerts = document.querySelectorAll('.alert[data-auto-dismiss]');
        
        alerts.forEach(alert => {
            const duration = parseInt(alert.dataset.autoDismiss) || 5000;
            
            setTimeout(() => {
                alert.style.opacity = '0';
                alert.style.transform = 'translateY(-10px)';
                setTimeout(() => alert.remove(), 300);
            }, duration);

            // Add close button if not present
            if (!alert.querySelector('.alert-dismiss')) {
                const closeBtn = document.createElement('button');
                closeBtn.className = 'alert-dismiss';
                closeBtn.setAttribute('aria-label', 'Close alert');
                closeBtn.innerHTML = '×';
                closeBtn.addEventListener('click', () => {
                    alert.style.opacity = '0';
                    alert.style.transform = 'translateY(-10px)';
                    setTimeout(() => alert.remove(), 300);
                });
                alert.appendChild(closeBtn);
            }
        });
    }

    // ==========================================================================
    // Form Validation
    // ==========================================================================

    function initFormValidation() {
        const forms = document.querySelectorAll('form[data-validate]');

        forms.forEach(form => {
            form.addEventListener('submit', (e) => {
                if (!validateForm(form)) {
                    e.preventDefault();
                    announce('Please correct the errors in the form', 'assertive');
                }
            });

            // Real-time validation
            const inputs = form.querySelectorAll('input, textarea, select');
            inputs.forEach(input => {
                input.addEventListener('blur', () => validateField(input));
                input.addEventListener('input', debounce(() => {
                    if (input.classList.contains('error')) {
                        validateField(input);
                    }
                }, 500));
            });
        });
    }

    function validateForm(form) {
        const inputs = form.querySelectorAll('input, textarea, select');
        let isValid = true;

        inputs.forEach(input => {
            if (!validateField(input)) {
                isValid = false;
            }
        });

        return isValid;
    }

    function validateField(field) {
        const value = field.value.trim();
        let isValid = true;
        let errorMessage = '';

        // Required validation
        if (field.hasAttribute('required') && !value) {
            isValid = false;
            errorMessage = field.dataset.errorRequired || 'This field is required';
        }

        // Email validation
        if (field.type === 'email' && value && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) {
            isValid = false;
            errorMessage = 'Please enter a valid email address';
        }

        // Min/Max length validation
        if (field.hasAttribute('minlength') && value.length < parseInt(field.minLength)) {
            isValid = false;
            errorMessage = `Minimum ${field.minLength} characters required`;
        }

        if (field.hasAttribute('maxlength') && value.length > parseInt(field.maxLength)) {
            isValid = false;
            errorMessage = `Maximum ${field.maxLength} characters allowed`;
        }

        // Update UI
        if (!isValid) {
            field.classList.add('error');
            field.setAttribute('aria-invalid', 'true');
            showFieldError(field, errorMessage);
        } else {
            field.classList.remove('error');
            field.setAttribute('aria-invalid', 'false');
            removeFieldError(field);
        }

        return isValid;
    }

    function showFieldError(field, message) {
        let errorEl = field.parentElement.querySelector('.form-error');
        
        if (!errorEl) {
            errorEl = document.createElement('div');
            errorEl.className = 'form-error';
            errorEl.id = `${field.id || field.name}-error`;
            field.parentElement.appendChild(errorEl);
            field.setAttribute('aria-describedby', errorEl.id);
        }

        errorEl.textContent = message;
    }

    function removeFieldError(field) {
        const errorEl = field.parentElement.querySelector('.form-error');
        if (errorEl) {
            errorEl.remove();
            field.removeAttribute('aria-describedby');
        }
    }

    // ==========================================================================
    // Initialization
    // ==========================================================================

    function init() {
        if (app.initialized) return;

        // Initialize all modals
        document.querySelectorAll('[data-modal]').forEach(element => {
            const modal = new Modal(element);
            app.modals.set(element.id, modal);
        });

        // Initialize all dropdowns
        document.querySelectorAll('[data-dropdown]').forEach(element => {
            const dropdown = new Dropdown(element);
            app.dropdowns.set(element.id, dropdown);
        });

        // Initialize mobile navigation
        initMobileNav();

        // Initialize alerts
        initAlerts();

        // Initialize form validation
        initFormValidation();

        // Loading overlay
        LoadingOverlay.init();

        // Skip link focus
        const skipLink = document.querySelector('.skip-link');
        if (skipLink) {
            skipLink.addEventListener('click', (e) => {
                e.preventDefault();
                const target = document.querySelector(skipLink.getAttribute('href'));
                if (target) {
                    target.setAttribute('tabindex', '-1');
                    target.focus();
                }
            });
        }

        app.initialized = true;
        console.log('App initialized successfully');
    }

    // Initialize on DOM ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }

    // Export to global scope for external access
    window.AppComponents = {
        LoadingOverlay,
        Modal,
        Dropdown,
        announce,
        formatFileSize,
        getCSRFToken,
    };

})();
