(() => {
    const form = document.getElementById('moyasarForm');
    if (!form) return;

    const data = form.dataset;
    if (!window.Moyasar) {
        const alert = document.createElement('p');
        alert.className = 'alert alert-danger';
        alert.textContent = data.language === 'ar'
            ? 'تعذر تحميل ميسر. حدّث الصفحة وحاول مجددًا.'
            : 'Could not load Moyasar. Refresh the page and try again.';
        form.appendChild(alert);
        return;
    }

    window.Moyasar.init({
        element: '#moyasarForm',
        amount: Number(data.amount),
        currency: 'SAR',
        description: 'EduSpace booking #' + data.booking,
        publishable_api_key: data.key,
        callback_url: data.callback,
        supported_networks: ['mada', 'visa', 'mastercard'],
        methods: ['creditcard'],
        language: data.language,
        metadata: {
            eduspace_payment_id: data.payment,
            eduspace_booking_id: data.booking,
            eduspace_user_id: data.organizer
        }
    });
})();
