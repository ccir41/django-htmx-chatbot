from django.conf import settings


def app_settings(request):
    """Expose project-wide display settings to every template.

    A context processor is a function Django calls for every template rendered
    with a request; the dict it returns is merged into the template's variables.
    It's registered in settings.TEMPLATES, and is why every template can use
    {{ APP_NAME }} without each view passing it.
    """
    return {'APP_NAME': settings.APP_NAME}
