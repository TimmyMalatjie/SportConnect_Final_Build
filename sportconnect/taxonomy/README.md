Owns controlled vocabularies: Sport, Interest, UserInterest and Hashtag.
Interests are categorized as sports, fitness goals, training methods, dietary
preferences or special interests. A migration seeds the initial 50 sport
catalog and common interest tags. Members select interests at sign-up or
manage them later from their profile; tagged posts, events and communities
use the same Interest records.

Reads from accounts.User. Other apps reference these via foreign key or
many-to-many; never store free-text sport, interest or hashtag values.
