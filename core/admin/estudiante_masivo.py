"""Acciones masivas del estudiante (extracto R6, solo movimiento)."""
from core.admin._common import *  # noqa: F401,F403


class EstudianteMasivoMixin:
    @admin.action(description='🏢 Escoger cliente (asignación masiva)')
    def asignar_cliente_masivo(self, request, queryset):
        """Asigna el mismo Cliente (organización) a todos los estudiantes seleccionados."""
        if 'aplicar' in request.POST:
            cliente_id = (request.POST.get('cliente_id') or '').strip()
            if not cliente_id:
                self.message_user(request, "Seleccione un cliente.", level=messages.ERROR)
                return redirect('admin:core_estudiante_changelist')

            cliente = Cliente.objects.filter(id=cliente_id, activo=True).first()
            if not cliente:
                self.message_user(request, "Cliente no válido o inactivo.", level=messages.ERROR)
                return redirect('admin:core_estudiante_changelist')

            ids = request.POST.getlist(helpers.ACTION_CHECKBOX_NAME)
            if not ids:
                self.message_user(request, "No se recibieron estudiantes seleccionados.", level=messages.ERROR)
                return redirect('admin:core_estudiante_changelist')

            qs = Estudiante.objects.filter(id__in=ids)
            n = qs.update(cliente=cliente)
            self.message_user(
                request,
                f"Se asignó el cliente «{cliente.nombre}» a {n} estudiante(s).",
                level=messages.SUCCESS,
            )
            return redirect('admin:core_estudiante_changelist')

        clientes = Cliente.objects.filter(activo=True).order_by('nombre')
        return render(
            request,
            'admin/asignar_cliente_estudiantes.html',
            {
                'estudiantes': queryset,
                'total_estudiantes': queryset.count(),
                'clientes': clientes,
                'action_checkbox_name': helpers.ACTION_CHECKBOX_NAME,
                'title': 'Escoger cliente — asignación masiva',
            },
        )

    @admin.action(description='📚 Inscribir en curso (masivo)')
    def inscribir_curso_masivo(self, request, queryset):
        """Inscribe estudiantes seleccionados en un curso (sin Excel)."""
        from core.curso.inscripcion_curso import inscribir_estudiante_en_curso

        if 'aplicar' in request.POST:
            curso_id = (request.POST.get('curso_id') or '').strip()
            if not curso_id:
                self.message_user(request, 'Seleccione un curso.', level=messages.ERROR)
                return redirect('admin:core_estudiante_changelist')
            curso = Curso.objects.filter(pk=curso_id, activo=True).first()
            if not curso:
                self.message_user(request, 'Curso no válido.', level=messages.ERROR)
                return redirect('admin:core_estudiante_changelist')
            ids = request.POST.getlist(helpers.ACTION_CHECKBOX_NAME)
            qs = Estudiante.objects.filter(id__in=ids)
            creados = 0
            for est in qs:
                _prog, creado = inscribir_estudiante_en_curso(est, curso)
                if creado:
                    creados += 1
            self.message_user(
                request,
                f'Inscripción en «{curso.nombre}»: {creados} nuevo(s), '
                f'{qs.count() - creados} ya inscrito(s).',
                level=messages.SUCCESS,
            )
            return redirect('admin:core_estudiante_changelist')

        cursos = Curso.objects.filter(activo=True).order_by('nombre')
        return render(
            request,
            'admin/inscribir_curso_masivo.html',
            {
                'estudiantes': queryset,
                'total_estudiantes': queryset.count(),
                'cursos': cursos,
                'action_checkbox_name': helpers.ACTION_CHECKBOX_NAME,
                'title': 'Inscribir en curso — masivo',
            },
        )


    def asignar_a_grupo_accion(self, request, queryset):
        """Asigna múltiples estudiantes a un grupo (existente o nuevo)"""
        if request.POST.get('aplicar') or 'apply' in request.POST:
            # Verificar si es grupo existente o nuevo
            grupo_tipo = request.POST.get('grupo_tipo', 'existente')
            
            if grupo_tipo == 'nuevo':
                # Crear nuevo grupo
                nuevo_nombre = request.POST.get('nuevo_nombre', '').strip()
                nuevo_emoji = request.POST.get('nuevo_emoji', '👥')
                nuevo_descripcion = request.POST.get('nuevo_descripcion', '').strip()
                
                if not nuevo_nombre:
                    self.message_user(request, "⚠️ Debes ingresar un nombre para el grupo", level=messages.WARNING)
                    return
                
                # Obtener el cliente del primer estudiante o None
                primer_estudiante = queryset.first()
                cliente = primer_estudiante.cliente if primer_estudiante else None
                
                # Crear el grupo
                grupo = GrupoEstudiantes.objects.create(
                    nombre=nuevo_nombre,
                    emoji=nuevo_emoji,
                    descripcion=nuevo_descripcion,
                    cliente=cliente,
                    creado_por=request.user,
                    activo=True
                )
                
                # Asignar estudiantes al nuevo grupo
                contador = 0
                for estudiante in queryset:
                    grupo.estudiantes.add(estudiante)
                    contador += 1
                
                self.message_user(
                    request,
                    f"✅ Grupo '{grupo.emoji} {grupo.nombre}' creado y {contador} estudiante(s) asignado(s)",
                    level=messages.SUCCESS
                )
                return redirect('admin:core_estudiante_changelist')
            
            else:
                # Usar grupo existente
                grupo_id = request.POST.get('grupo')
                if not grupo_id:
                    self.message_user(request, "⚠️ Debes seleccionar un grupo", level=messages.WARNING)
                    return
                
                try:
                    grupo = GrupoEstudiantes.objects.get(id=grupo_id)
                    contador = 0
                    for estudiante in queryset:
                        grupo.estudiantes.add(estudiante)
                        contador += 1
                    
                    self.message_user(
                        request,
                        f"✅ {contador} estudiante(s) asignado(s) al grupo '{grupo.nombre}'",
                        level=messages.SUCCESS
                    )
                    return redirect('admin:core_estudiante_changelist')
                except GrupoEstudiantes.DoesNotExist:
                    self.message_user(request, "❌ El grupo seleccionado no existe", level=messages.ERROR)
                    return redirect('admin:core_estudiante_changelist')
        
        # Mostrar formulario de selección de grupo
        grupos = GrupoEstudiantes.objects.all().order_by('nombre')
        context = {
            'title': f'Asignar {queryset.count()} estudiantes a un grupo',
            'queryset': queryset,
            'grupos': grupos,
            'opts': self.model._meta,
            'action_checkbox_name': helpers.ACTION_CHECKBOX_NAME,
        }
        return render(request, 'admin/asignar_grupo.html', context)
    asignar_a_grupo_accion.short_description = "👥 Asignar estudiantes a un grupo"
