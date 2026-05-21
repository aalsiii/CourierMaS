$(document).ready(function() {
    setTimeout(() => $('.alert').fadeOut('slow'), 5000);
    $('main').addClass('fade-in');
});

function formatCurrency(amount) {
    return new Intl.NumberFormat('en-IN', {
        style: 'currency',
        currency: 'INR'
    }).format(amount);
}

function formatDate(date) {
    return new Date(date).toLocaleDateString('en-IN', {
        day: '2-digit', month: '2-digit', year: 'numeric'
    });
}

function confirmAction(msg, fn) {
    if (confirm(msg)) fn();
}

const API = {
    get: async url => { const r = await fetch(url); return r.json(); },
    post: async (url, data) => {
        const r = await fetch(url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });
        return r.json();
    }
};

const Notification = {
    show: (msg, type = 'info') => {
        const alert = $(`<div class="alert alert-${type}">${msg}</div>`);
        $('.container-fluid:first').prepend(alert);
        setTimeout(() => alert.fadeOut(() => alert.remove()), 3000);
    },
    success: msg => Notification.show(msg, 'success'),
    error: msg => Notification.show(msg, 'danger'),
    warning: msg => Notification.show(msg, 'warning'),
    info: msg => Notification.show(msg, 'info')
};

function exportToCSV(data, filename) {
    const csv = data.map(r => r.map(c => `"${c}"`).join(',')).join('\n');
    const blob = new Blob([csv], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    window.URL.revokeObjectURL(url);
}

document.querySelectorAll('input[type="tel"]').forEach(i => {
    i.addEventListener('input', e => {
        let v = e.target.value.replace(/\D/g, '').slice(0,10);
        if (v.length > 5) v = v.slice(0,5) + '-' + v.slice(5);
        e.target.value = v;
    });
});

document.querySelectorAll('.btn-delete').forEach(b => {
    b.addEventListener('click', e => {
        if (!confirm('Are you sure?')) e.preventDefault();
    });
});