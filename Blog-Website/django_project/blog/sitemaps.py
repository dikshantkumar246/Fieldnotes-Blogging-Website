from django.contrib.sitemaps import Sitemap

from .models import Post


class PublishedPostSitemap(Sitemap):
    changefreq = 'weekly'
    priority = 0.7

    def items(self):
        return Post.objects.filter(status=Post.Status.PUBLISHED).only(
            'pk', 'updated_at'
        )

    def lastmod(self, post):
        return post.updated_at
