const mongoose = require('mongoose');

const NoteSchema = mongoose.Schema({
  title: {
    type: String,
    trim: true,
    default: 'Untitled Note'
  },
  content: {
    type: String,
    required: true,
    trim: true
  },
  tags: [{
    type: String,
    trim: true
  }]
}, {
  timestamps: true
});

NoteSchema.index({
  title: 'text',
  content: 'text'
});

module.exports = mongoose.model('Note', NoteSchema);
