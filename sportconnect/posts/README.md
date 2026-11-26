Owns content, comments, reactions, mentions and encouragement:
Post, PostMedia, PostRevision, Comment, Reaction, Mention and
EncouragementMessage. Comment, Reaction, Mention and
EncouragementMessage use a generic target (content_type/object_id) so other
apps' content can be commented on and reacted to without duplicating models.
Reads from accounts.User, taxonomy.Hashtag and media.MediaAsset.

Authors can manage drafts, scheduled posts, published posts and archives in the
content studio. Draft text is autosaved; multiple media files can be attached
to a post, and existing post types, hashtags and interests provide content
categories and tags. Scheduled publishing requires the
`python manage.py publish_scheduled_posts` command to be run periodically by
the deployment scheduler. The calendar displays each author's scheduled posts.

Public posts provide manual share links that open external platform composers.
They do not publish automatically to third-party accounts; no external social
platform credentials or APIs are configured.

Post authors can add custom search titles and descriptions, receive an SEO
checklist with keyword suggestions, and enter image alt text during upload.
Unspecified image descriptions fall back to the uploaded filename. Public,
published posts are included in the XML sitemap and use privacy-filtered
structured data; private posts are not listed or given public structured data.
The site publishes `/sitemap.xml` and a `robots.txt` sitemap reference.
