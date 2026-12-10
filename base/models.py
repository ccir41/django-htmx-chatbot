from django.db import models


class TimeStampModel(models.Model):
    """Common fields that every model in this project gets.

    Other models inherit from this class instead of `models.Model`, so they all
    get these columns without repeating them (DRY: Don't Repeat Yourself).
    """

    created_at = models.DateTimeField(auto_now_add=True)  # set once, when the row is created
    updated_at = models.DateTimeField(auto_now=True)      # set again on every save()
    created_by = models.ForeignKey(
        'user.User',
        on_delete=models.SET_NULL,  # deleting a user keeps their rows, just without an author
        null=True,
        blank=True,
        related_name='+',  # '+' = don't create a reverse accessor like user.timestampmodel_set
    )
    updated_by = models.ForeignKey(
        'user.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='+'
    )
    # "Soft delete": rows are hidden by filtering on this flag instead of being
    # removed, so data can be recovered. Queries must remember to filter it.
    is_deleted = models.BooleanField(default=False)

    class Meta:
        # abstract = no table for TimeStampModel itself; its fields are copied
        # into the tables of the models that inherit from it.
        abstract = True
        ordering = ['-created_at']
