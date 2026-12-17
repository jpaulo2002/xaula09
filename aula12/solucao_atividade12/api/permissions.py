from rest_framework import permissions


class EhProdutor(permissions.BasePermission):
    message = "Esta área é só para produtores."

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and hasattr(request.user, "produtor")
        )


class EhDonoDoProduto(permissions.BasePermission):
    message = "Este produto é de outro produtor."

    def has_object_permission(self, request, view, produto):
        return produto.produtor.usuario_id == request.user.id
