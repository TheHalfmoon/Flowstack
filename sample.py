"""Small invented dataset. No network requests or real-world metrics."""
from datetime import date,timedelta

def demo():
    profiles=[
        ("Daybreak","maya","Reels","Coffee","How much coffee fits in one bag?","Can I buy this online?","I wish I could pack just one cup."),
        ("Northline","noor","TikTok","Coffee","هل تكفي ملعقة واحدة؟","كم السعر؟","أخاف أن يتسرب الماء في الحقيبة."),
        ("Fieldnote","lu","Reels","Travel","3 things I pack for an early train","Will this fit my bag?","The second lid takes up space."),
        ("Daybreak","omar","Shorts","Coffee","The lid test before a long commute","Too expensive for me.","I need to see the seal."),
        ("Northline","rana","Shorts","Travel","كيف ترتب حقيبة السفر؟","من وين أشتريه؟","أحتاج مقاسًا أصغر."),
        ("Fieldnote","ken","TikTok","Travel","One backpack for a weekend away","Where can I order this?","I cannot find the small size.")]
    rows=[]
    for j,(brand,account,platform,topic,hook,comment,review) in enumerate(profiles):
        for i in range(10):
            when=date(2026,12,29)-timedelta(days=(9-i)*2+j%3)
            rows.append(dict(id=f'P{j+1}-{i+1:02}',brand=brand,account=account,platform=platform,
                date=str(when),kind="video",views=(1200+j*410+i*70) if i!=9 else [16400,12500,6200,9100,11400,7900][j],
                topic=topic,format=["Walkthrough","Comparison","Field test"][(i+j)%3],
                hook=hook if i==9 else ["A closer look at the details","What fits inside?","Two ways to pack light"][i%3],
                visual=["Tabletop","Split screen","Handheld"][i%3],source=f"https://studio{j%3}.example/{account}/{i}",
                comments=[comment] if i>=7 else [],review=review if i==9 else ""))
        rows.append(dict(id=f'AD-{j+1}',brand=brand,account=account,platform="Paid",date=str(date(2026,12,4+j*3)),
                         last_seen="2026-12-28",kind="ad",views=2200*(j+1),topic=topic,format="Field test",
                         hook=hook,visual="Handheld",source=f"https://paid.example/{j}"))
    return rows
