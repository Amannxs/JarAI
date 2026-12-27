// Measure complete paragraphs with the actual print fonts. Never truncate a story.
function fitEdition(){
  const sizes=[]
  for(const news of document.querySelectorAll('.news')){
    const bands=[...news.querySelectorAll('section')]
    const gallery=news.closest('.gallery')
    const weights=gallery?[1,1,1]:[1.18,1.1,0.9]
    const total=weights.reduce((a,b)=>a+b)
    bands.forEach((s,i)=>s.style.height=100*weights[i]/total+'%')
    for(const a of news.querySelectorAll('article')){
      const story=a.firstElementChild
      const available=a.parentElement.clientHeight-5
      const measure=(s)=>{
        story.style.fontSize=s+'px'
        story.style.setProperty('--pic',Math.max(100,(gallery?350:(a.style.gridColumn.includes('5')?343:235))+(s-18)*23)+'px')
        return story.getBoundingClientRect().height
      }
      let low=11, high=gallery?21:23
      for(let i=0;i<8;i++){
        const mid=(low+high)/2
        if(measure(mid)<=available) low=mid
        else high=mid
      }
      const h=measure(low)
      if(h>available || story.scrollWidth>story.clientWidth+1) throw Error(story.innerText.slice(0,65))
      sizes.push([Math.round(low*10)/10,Math.round(h/available*100)])
    }
  }
  return sizes
}
window.addEventListener('load',async()=>{await document.fonts.ready;fitEdition()})
