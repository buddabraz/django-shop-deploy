from django import forms

from .models import Product


class MultipleImageInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.ImageField):
    def clean(self, data, initial=None):
        if not data:
            return []
        clean_image = super().clean
        return [clean_image(image) for image in data]


class ProductForm(forms.ModelForm):
    images = MultipleImageField(required=False, widget=MultipleImageInput, label="Фотографии")

    class Meta:
        model = Product
        fields = ("name", "price", "description", "discount", "preview")
