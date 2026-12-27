    if(keys[0]==='imageDigests'){
     const ids=keys.length===2?[keys[1]]:Object.keys(old.imageDigests||sourceDoc.imageDigests)
     for(const id of ids){
      const pair=[old,sourceDoc].map((doc,i)=>Object.hasOwn(doc.imageDigests||{},id)?(i?'更新後の画像':'更新前の画像'):undefined)
      differences.push({path:'画像　›　'+id,pair})
     }
     continue
    }
