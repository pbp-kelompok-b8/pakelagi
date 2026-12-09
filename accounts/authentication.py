from rest_framework.authentication import TokenAuthentication, get_authorization_header


class TokenOrSessionAuthentication(TokenAuthentication):
    """Keep legacy guest 403 responses while challenging invalid token clients."""

    def authenticate_header(self, request):
        header = get_authorization_header(request).split()
        if header and header[0].lower() == self.keyword.lower().encode():
            return super().authenticate_header(request)
        return None
