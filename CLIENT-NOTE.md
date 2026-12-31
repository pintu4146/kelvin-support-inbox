# A Monday pilot for Kelvin Support

Hi team,

I recommend starting on Monday with your three agents reviewing automatic replies to service-status questions. **I wouldn’t switch on automatic sending for the whole inbox.** One customer reported a burning smell from a microwave. Another reported a technician asking for cash. Both need someone to take ownership quickly.

I replayed the 24 emails against your 7 am ticket export. The tool wrote **8 replies** to a local outbox, flagged **14 emails** for your team and separated **2** for accounts payable and partnerships. Nothing went to customers.

Open the inbox and search for **SR-40099**. The first email gets the scheduled visit window. When another email asks about the same ticket later that day, the tool shows the earlier reply and asks an agent to check for changes. For **SR-40112**, three emails ask where the technician is. The export shows a booking, but only dispatch can tell us where the technician is.

There are two gaps to close before sending. The export includes closed tickets and can go stale during the day. The emails also lack sender addresses, so we can’t verify who is entitled to see a booking. I’d connect a read-only feed of current tickets and check the sender against the customer on each ticket. I’d keep attachments and identity documents out of the model. The pilot masks the phone and Aadhaar numbers and runs locally.

**For the first week**, please nominate a safety contact and have agents mark each proposed reply as correct or record the change they’d make. We’ll compare those decisions with actual replies and check missed escalations, repeat contacts and time saved. Any incorrect disclosure or missed safety case should stop the rollout.

If the checks hold up, I’d enable sending first for verified customers asking about a single future appointment, with a switch your team can use to pause it. Refunds, cancellations and complaints would stay with people.

Best,

Pintu
