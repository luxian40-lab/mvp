"""Borrado de estudiantes (extracto R6, solo movimiento)."""
from core.admin._common import *  # noqa: F401,F403


class EstudianteBorradoMixin:
    def delete_model(self, request, obj):
        """Eliminar un estudiante individual con manejo seguro de relaciones CASCADE"""
        try:
            nombre = obj.nombre or obj.cedula
            # Eliminar relaciones en orden para evitar timeouts
            from core.models import (
                WhatsappLog, EnvioLog, ProgresoEstudiante, ModuloCompletado,
                ResultadoExamen, RespuestaEjercicio, InteraccionLog,
                SolicitudSoporte, Certificado
            )
            from core.gamificacion import PerfilGamificacion, BadgeEstudiante, TransaccionPuntos
            from core.analitica.models_extras import EnvioProgramado, PQRS, InvitacionGrupo, GrupoEstudiantes
            from core.gamificacion.recompensas import CanjeRecompensa
            
            # Limpiar relaciones vinculadas al teléfono
            if obj.telefono:
                WhatsappLog.objects.filter(telefono=obj.telefono).delete()
            
            # Limpiar WhatsappLog por FK (SET_NULL)
            WhatsappLog.objects.filter(estudiante=obj).update(estudiante=None)
            
            # Limpiar relaciones por FK directas
            EnvioLog.objects.filter(estudiante=obj).delete()
            InteraccionLog.objects.filter(estudiante=obj).delete()
            SolicitudSoporte.objects.filter(estudiante=obj).delete()
            RespuestaEjercicio.objects.filter(estudiante=obj).delete()
            ResultadoExamen.objects.filter(estudiante=obj).delete()
            
            # Modelos extras
            EnvioProgramado.objects.filter(estudiante=obj).delete()
            PQRS.objects.filter(estudiante=obj).delete()
            InvitacionGrupo.objects.filter(estudiante=obj).delete()
            CanjeRecompensa.objects.filter(estudiante=obj).delete()
            
            # M2M relations
            for grupo in GrupoEstudiantes.objects.filter(estudiantes=obj):
                grupo.estudiantes.remove(obj)
            
            # Progresos y sus dependencias
            progresos = ProgresoEstudiante.objects.filter(estudiante=obj)
            for prog in progresos:
                ModuloCompletado.objects.filter(progreso=prog).delete()
            progresos.delete()
            
            Certificado.objects.filter(estudiante=obj).delete()
            TransaccionPuntos.objects.filter(perfil__estudiante=obj).delete()
            BadgeEstudiante.objects.filter(estudiante=obj).delete()
            PerfilGamificacion.objects.filter(estudiante=obj).delete()
            
            obj.delete()
            self.message_user(request, f"✅ Estudiante '{nombre}' eliminado correctamente", level=messages.SUCCESS)
        except Exception as e:
            self.message_user(request, f"❌ Error eliminando estudiante: {str(e)}", level=messages.ERROR)

    def delete_queryset(self, request, queryset):
        """Eliminar múltiples estudiantes con manejo seguro"""
        total = queryset.count()
        errores = 0
        for estudiante in queryset:
            try:
                self.delete_model(request, estudiante)
            except Exception:
                errores += 1
        if errores:
            self.message_user(request, f"⚠️ {total - errores} eliminados, {errores} con error", level=messages.WARNING)

    @admin.action(description='🗑️ Eliminar seleccionados (irreversible)')
    def eliminar_estudiantes_seguro(self, request, queryset):
        """Elimina estudiantes seleccionados tras confirmación con tecleo ELIMINAR."""
        if request.POST.get('aplicar') == '1':
            confirm = (request.POST.get('confirmacion') or '').strip()
            ids = request.POST.getlist(helpers.ACTION_CHECKBOX_NAME)
            queryset = Estudiante.objects.filter(id__in=ids) if ids else queryset.none()
            if confirm != 'ELIMINAR':
                self.message_user(
                    request,
                    'Debe escribir exactamente ELIMINAR para confirmar el borrado.',
                    level=messages.ERROR,
                )
            elif not queryset.exists():
                self.message_user(request, 'No se recibieron estudiantes seleccionados.', level=messages.ERROR)
                return redirect('admin:core_estudiante_changelist')
            else:
                total = queryset.count()
                errores = 0
                for estudiante in queryset:
                    try:
                        self.delete_model(request, estudiante)
                    except Exception:
                        errores += 1
                if errores == 0:
                    self.message_user(
                        request,
                        f'✅ {total} estudiante(s) eliminado(s) correctamente',
                        level=messages.SUCCESS,
                    )
                else:
                    self.message_user(
                        request,
                        f'⚠️ {total - errores} eliminados, {errores} con error',
                        level=messages.WARNING,
                    )
                return redirect('admin:core_estudiante_changelist')

        return render(
            request,
            'admin/eliminar_estudiantes_confirm.html',
            {
                'estudiantes': queryset,
                'total_estudiantes': queryset.count(),
                'action_checkbox_name': helpers.ACTION_CHECKBOX_NAME,
                'title': 'Eliminar estudiantes seleccionados',
            },
        )