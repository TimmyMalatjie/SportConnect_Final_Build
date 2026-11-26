Owns every uploaded file and its processing: MediaAsset, MediaRendition and
MediaProcessingJob. Other apps store a foreign key to MediaAsset for avatar,
cover_image, thumbnail, attachment, proof and document fields; no bare file
fields anywhere else. Public uploads live under MEDIA_ROOT (media/public);
private documents belong to verification and health and use PRIVATE_MEDIA_ROOT.
