"""Probar conexion Gmail."""
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render

@staff_member_required
def test_email_gmail_view(request):
    """Vista para probar la configuración de Gmail"""
    from ..email_test import test_gmail_connection, format_email_status_html
    
    context = {
        'title': 'Probar Conexión Gmail',
        'status_html': format_email_status_html(),
        'resultado': None
    }
    
    if request.method == 'POST':
        success, message = test_gmail_connection()
        context['resultado'] = {
            'success': success,
            'message': message
        }
    
    return render(request, 'admin/test_email.html', context)
