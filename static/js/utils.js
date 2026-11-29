/**
 * MedCare - Utility Functions
 * Helper scripts for navigation, notifications, formatting, and authentication
 */

// Logout user and redirect to home
async function logout() {
    try {
        await fetch('/api/logout', { method: 'POST' });
    } catch (e) {
        console.error('Logout error:', e);
    } finally {
        window.location.href = '/';
    }
}

// Mobile navigation menu toggle
function toggleNav() {
    const navLinks = document.getElementById('navLinks');
    if (navLinks) {
        navLinks.classList.toggle('show');
    }
}

// Format date string to Indian standard format (e.g., 25 Nov 2024)
function formatDate(dateStr) {
    if (!dateStr) return '';
    const d = new Date(dateStr);
    if (isNaN(d.getTime())) return dateStr;
    return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
}

// Get up to 2 uppercase initials from a name (e.g., "John Doe" -> "JD")
function getInitials(name) {
    if (!name) return '?';
    return name.trim().split(/\s+/).map(w => w[0]).join('').toUpperCase().slice(0, 2);
}

// Show smooth toast notification
function showToast(message, type = 'info') {
    let container = document.getElementById('toast-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'toast-container';
        container.className = 'toast-container';
        document.body.appendChild(container);
    }
    
    const toast = document.createElement('div');
    toast.className = `toast toast-${type} slide-up`;
    
    // Add appropriate icon prefix based on toast type
    const icons = {
        success: '✓ ',
        error: '✕ ',
        warning: '⚠ ',
        info: 'ℹ '
    };
    
    toast.textContent = `${icons[type] || ''}${message}`;
    container.appendChild(toast);
    
    // Smooth exit animation after 3 seconds
    setTimeout(() => {
        toast.style.transition = 'opacity 0.3s ease, transform 0.3s ease';
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(100%)';
        setTimeout(() => {
            if (toast.parentNode) {
                toast.parentNode.removeChild(toast);
            }
        }, 300);
    }, 3000);
}

// Consistent avatar background color derived from name string
function getAvatarColor(name) {
    const colors = ['#5b8def', '#4db6ac', '#e57373', '#ffb74d', '#9575cd', '#4fc3f7', '#81c784', '#ff8a65'];
    if (!name) return colors[0];
    let hash = 0;
    for (let i = 0; i < name.length; i++) {
        hash = name.charCodeAt(i) + ((hash << 5) - hash);
    }
    return colors[Math.abs(hash) % colors.length];
}
