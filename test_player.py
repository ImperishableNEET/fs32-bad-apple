"""Boot the portable in Firefox and check physical scanout, pause, credits and replay."""
import os
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

file = Path(sys.argv[1]).resolve()
with sync_playwright() as p:
    cached = sorted((Path(os.environ['LOCALAPPDATA'])/'ms-playwright').glob('firefox-*/firefox/firefox.exe'))
    browser = p.firefox.launch(executable_path=cached[-1] if cached else None)
    page = browser.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(file.as_uri())
    frame = page.frame_locator('#cartridge-screen')
    play = frame.locator('#play')
    canvas = frame.locator('canvas')
    play.wait_for()
    def pixels():
        return canvas.evaluate("""c => {const a=c.getContext('2d').getImageData(0,0,320,240).data;
        let count=0, centroid=0; for(let i=0;i<a.length;i+=4) if(a[i]>200) {count++;centroid+=(i/4)%320;}
        return [count,centroid/(count||1)]}""")
    first = pixels()
    play.click()
    frame_document = page.frames[-1]
    frame_document.wait_for_function("""([startCount,startX]) => {
        const canvas=document.querySelector('canvas');
        if(Number(canvas.dataset.frame)<3) return false;
        const rgba=canvas.getContext('2d').getImageData(0,0,320,240).data;
        let count=0,sum=0;
        for(let i=0;i<rgba.length;i+=4) if(rgba[i]>200) {count++;sum+=(i/4)%320;}
        return count!==startCount || Math.abs(sum/(count||1)-startX)>0.5;
    }""",arg=first)
    play.click()
    held = canvas.get_attribute('data-frame')
    changed = pixels()
    page.wait_for_timeout(300)
    assert held == canvas.get_attribute('data-frame') and int(held) > 0
    assert first != changed,(first,changed)
    play.click()
    frame.get_by_role('button',name='Replay').wait_for(timeout=300000)
    assert pixels()[0] > 1000
    play.click()
    frame_document.wait_for_function("""() => {
        const frame=Number(document.querySelector('canvas').dataset.frame);
        return frame>0 && frame<24 && document.querySelector('#play').textContent==='Pause';
    }""",timeout=8000)
    assert not errors,errors
    print('Verified physical scanout, pause, credits, replay.', first, changed, held)
    browser.close()
