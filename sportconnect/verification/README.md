Owns ID, qualification, organization, achievement and competition-result
checks: VerificationRequest and VerificationDocument. Documents are stored
under the private/ upload prefix and must never be served by a public URL.
is_verified flags on other models are changed only by the verification
service, never directly. Reads from accounts.User and media.MediaAsset.
