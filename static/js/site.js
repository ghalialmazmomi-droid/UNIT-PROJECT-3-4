(() => {
    const root = document.documentElement;
    const toggle = document.getElementById('themeToggle');

    // Apply and save the theme preference
    const applyTheme = (theme) => {
        root.dataset.bsTheme = theme;
        try {
            localStorage.setItem('eduspace-theme', theme);
        } catch (error) {
            // Keep the theme active if storage is unavailable
        }

        // Update the icon and accessible label
        const icon = toggle?.querySelector('i');
        if (icon) icon.className = theme === 'dark' ? 'bi bi-sun' : 'bi bi-moon-stars';
        if (toggle) {
            toggle.setAttribute('aria-pressed', String(theme === 'dark'));
            const arabic = root.lang === 'ar';
            toggle.setAttribute('aria-label', theme === 'dark' ?
                (arabic ? 'التبديل إلى المظهر الفاتح' : 'Switch to light mode') :
                (arabic ? 'التبديل إلى المظهر الداكن' : 'Switch to dark mode'));
        }
    };

    // Apply the saved theme on load
    applyTheme(root.dataset.bsTheme || 'light');
    toggle?.addEventListener('click', () =>
        // Toggle light and dark modes
        applyTheme(root.dataset.bsTheme === 'dark' ? 'light' : 'dark'));

    // Confirm before submitting marked forms
    document.querySelectorAll('form[data-confirm]').forEach((form) => {
        form.addEventListener('submit', (event) => {
            if (!window.confirm(form.dataset.confirm)) event.preventDefault();
        });
    });
})();
