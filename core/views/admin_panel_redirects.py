"""Redirects y vistas ligeras del admin panel."""
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import redirect, render

@staff_member_required
def dashboard_view(request):
    """Redirige al dashboard de métricas completo (contexto histórico incompleto aquí rompía la plantilla)."""
    from django.shortcuts import redirect
    from django.urls import reverse

    target = reverse('dashboard_metrics')
    qs = request.META.get('QUERY_STRING', '')
    if qs:
        return redirect(f'{target}?{qs}')
    return redirect(target)

@staff_member_required
def instrucciones_view(request):
    """Vista para mostrar el instructivo completo de eki."""
    return render(request, 'admin/instrucciones.html')

@staff_member_required
def importar_estudiantes(request):
    """Compat: redirige al importador LatAm del ModelAdmin (fuente de verdad)."""
    from django.shortcuts import redirect

    return redirect('admin:core_estudiante_importar')
